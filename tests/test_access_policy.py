import base64
import os
import shutil
import socket
import subprocess
import sys
import time
from types import SimpleNamespace
import urllib.error
import urllib.request

import pytest
import yaml

from hermesbaby.web_access_ctrl import create_htaccess_entries as access


@pytest.fixture
def resolve(monkeypatch):
    def lookup(name):
        if name == "missing":
            return None, None
        if name == "team":
            return "group", "Require ldap-group CN=team,OU=Groups,DC=example"
        return "user", f'Require user "{name}"'

    monkeypatch.setattr(access, "get_ldap_path", lookup)


def generate(tmp_path, config):
    source = tmp_path / "htaccess.yaml"
    output = tmp_path / ".htaccess"
    source.write_text(yaml.safe_dump(config), encoding="utf-8")
    access.main([], source, output, None)
    return output.read_text(encoding="utf-8")


def test_legacy_and_explicit_read_are_equivalent(tmp_path, resolve):
    read = {"ldap-user": ["bob", "alice", "alice"], "ldap-group": ["team"]}
    legacy = generate(tmp_path, read)
    explicit = generate(tmp_path, {"read": read})
    assert legacy == explicit
    policy = access.policy_from_htaccess(tmp_path / ".htaccess")
    assert policy == access.normalize_policy(read)
    assert "Read permissions (GET/HEAD)" in access.render_access_information(policy)
    assert "Not permitted." in access.render_access_information(policy)
    assert "Require method GET HEAD" in legacy
    assert "Require method DELETE" not in legacy
    assert "Require method PUT" not in legacy


@pytest.mark.parametrize(
    "config,methods",
    [
        ({"read": {}}, []),
        ({"delete": {"ldap-user": ["alice"]}}, ["DELETE"]),
        ({"read": {"ldap-user": ["alice"]}}, ["GET HEAD"]),
        ({"read": {"ldap-user": ["alice"]}, "delete": {"ldap-group": ["team"]}}, ["GET HEAD", "DELETE"]),
        ({"read": {"ldap-user": ["missing"]}}, []),
    ],
)
def test_method_branches(tmp_path, resolve, config, methods):
    output = generate(tmp_path, config)
    for method in ("GET HEAD", "DELETE", "PUT"):
        assert (f"Require method {method}" in output) == (method in methods)
    assert ("Require all denied" in output) == (not methods)
    assert "AuthMerging Off" in output


@pytest.mark.parametrize(
    "config,diagnostic",
    [
        ([], "mapping"),
        ({"ldap-user": [], "delete": {}}, "mix"),
        ({"read": {}, "write": {}}, "Unknown operation"),
        ({"write": {}}, "Unknown operation"),
        ({"read": []}, "read must be a mapping"),
        ({"delete": {"users": ["alice"]}}, "unknown principal"),
        ({"read": {"ldap-user": "alice"}}, "list"),
        ({"read": {"ldap-user": ["alice\nRequire all granted"]}}, "control"),
    ],
)
def test_invalid_policies(config, diagnostic):
    with pytest.raises(ValueError, match=diagnostic):
        access.normalize_policy(config)


def test_policy_html_is_escaped():
    policy = access.normalize_policy({"read": {"ldap-user": ['<img src=x onerror="x">']}})
    rendered = access.render_access_information(policy)
    assert "<img" not in rendered
    assert "&lt;img" in rendered
    assert "&#34;x&#34;" in rendered or "&quot;x&quot;" in rendered


def test_sphinx_page_context_preserves_existing_content(tmp_path, resolve):
    generate(tmp_path, {"read": {"ldap-user": ["alice"]}})
    context = {"body": '<p>Existing <a href="other.html">link</a></p>'}
    access.add_access_information(None, "other", None, context, None,
                                  policy_path=tmp_path / ".htaccess", master_doc="index")
    assert "Read permissions" not in context["body"]
    access.add_access_information(None, "index", None, context, None,
                                  policy_path=tmp_path / ".htaccess", master_doc="index")
    assert '<a href="other.html">link</a>' in context["body"]
    assert "Read permissions (GET/HEAD)" in context["body"]
    assert "Deletion permissions (DELETE)" in context["body"]
    assert "Not permitted." in context["body"]


def test_sphinx_build_renders_access_information(tmp_path, resolve):
    pytest.importorskip("sphinx.application")
    webroot = tmp_path / "web_root"
    webroot.mkdir()
    generate(webroot, {"read": {"ldap-user": ['<img src=x onerror="x">']},
                       "delete": {"ldap-group": ["team"]}})
    source = tmp_path / "source"
    source.mkdir()
    (source / "conf.py").write_text(
        "from functools import partial\n"
        "from hermesbaby.web_access_ctrl.create_htaccess_entries import add_access_information, access_policy_outdated\n"
        "project = 'Example'\n"
        f"html_extra_path = [{str(webroot)!r}]\n"
        "def setup(app):\n"
        f"    app.connect('html-page-context', partial(add_access_information, policy_path={str(webroot / '.htaccess')!r}, master_doc='index'))\n"
        "    app.connect('env-get-outdated', partial(access_policy_outdated, master_doc='index'))\n"
    )
    (source / "index.rst").write_text(
        "Welcome\n=======\n\n`Original link <https://example.com/>`_\n"
    )
    output = tmp_path / "html"
    command = [sys.executable, "-m", "sphinx", "-q", "-W", "-b", "html", str(source), str(output)]
    subprocess.run(command, check=True, capture_output=True)
    page = (output / "index.html").read_text(encoding="utf-8")
    assert "Original link" in page
    assert "Read permissions (GET/HEAD)" in page
    assert "Deletion permissions (DELETE)" in page
    assert "team" in page
    assert "<img src=x" not in page
    assert "&lt;img" in page
    generate(webroot, {"delete": {"ldap-user": ["deleter"]}})
    subprocess.run(command, check=True, capture_output=True)
    page = (output / "index.html").read_text(encoding="utf-8")
    assert "Read permissions (GET/HEAD)" in page
    assert "Not permitted." in page
    assert "deleter" in page
    assert "team" not in page
    assert (output / ".htaccess").read_text() == (webroot / ".htaccess").read_text()


def test_pdf_index_template_displays_escaped_access_policy():
    from pathlib import Path
    from jinja2 import Environment, FileSystemLoader

    template_dir = Path(access.__file__).parent.parent / "additional-files-for-out"
    template = Environment(loader=FileSystemLoader(template_dir)).get_template("index.html.jinja")
    policy = access.normalize_policy({"read": {"ldap-user": ['<img src=x onerror="x">']}})
    page = template.render(title="Example", basename="Example",
                           access_information=access.render_access_information(policy))
    assert '<iframe id="pdf-viewer"' in page
    assert "Read permissions (GET/HEAD)" in page
    assert "Deletion permissions (DELETE)" in page
    assert "Not permitted." in page
    assert "&lt;img" in page
    assert "<img src=x" not in page


def test_ldap_resolution_and_quoting(monkeypatch):
    group = SimpleNamespace(dn=r'CN=Team \"A\"\, %{literal} $1 ${literal},OU=Groups,DC=example\ ')

    class ADUser:
        @staticmethod
        def from_cn(name):
            return SimpleNamespace(dn="CN=person,OU=People,DC=example")

    class ADGroup:
        @staticmethod
        def from_cn(name):
            return group

    fake_pyad = SimpleNamespace(aduser=SimpleNamespace(ADUser=ADUser),
                                adgroup=SimpleNamespace(ADGroup=ADGroup))
    monkeypatch.setitem(sys.modules, "pyad", fake_pyad)
    assert access.get_ldap_path('alice "A"') == ("user", 'Require user "alice \\"A\\""')
    expected = (
        "group",
        r"Require ldap-group CN=Team \134\042A\134\042\134, \045{literal} \0441 \044{literal},OU=Groups,DC=example\134\040",
    )
    monkeypatch.setattr(ADUser, "from_cn", lambda name: None)
    assert access.get_ldap_path("team") == expected
    monkeypatch.setattr(ADUser, "from_cn", lambda name: group)
    assert access.get_ldap_path("team") == expected


def test_legacy_unrelated_settings_and_empty_operations():
    policy = access.normalize_policy({"ldap-user": ["alice"], "unrelated": "setting"})
    assert policy == access.normalize_policy({"read": {"ldap-user": ["alice"]}, "delete": None})
    assert access.policy_from_htaccess("/nonexistent/hermesbaby/.htaccess") == access.normalize_policy({})


def test_group_expansion_remains_read_only(tmp_path, monkeypatch, resolve):
    calls = []
    monkeypatch.setattr(access, "expand_users", lambda groups: calls.append(groups) or ["alice"])
    source = tmp_path / "policy.yaml"
    source.write_text(yaml.safe_dump({"read": {"ldap-group": ["team"]}, "delete": {"ldap-group": ["other"]}}))
    access.main([], source, tmp_path / ".htaccess", tmp_path / "expanded.yaml")
    assert calls == [["team"]]
    assert yaml.safe_load((tmp_path / "expanded.yaml").read_text()) == {"expanded-users": ["alice"]}


def test_apache_method_authorization(tmp_path, monkeypatch):
    apache = shutil.which("apache2")
    htpasswd = shutil.which("htpasswd")
    modules = "/usr/lib/apache2/modules"
    required = ["mpm_event", "authn_core", "authn_file", "auth_basic",
                "authz_core", "authz_user", "authz_groupfile", "ldap", "authnz_ldap"]
    if not apache or not htpasswd or not all(os.path.exists(f"{modules}/mod_{name}.so") for name in required):
        pytest.skip("Apache 2.4 and authentication modules are required")

    docroot = tmp_path / "www"
    docroot.mkdir()
    (docroot / "index.html").write_text("hello")
    password_file = tmp_path / "passwords"
    for index, name in enumerate(("reader", "deleter", "member", "other")):
        subprocess.run([htpasswd, "-b" + ("c" if index == 0 else ""), "-m", str(password_file), name, "password"],
                       check=True, capture_output=True)
    group_file = tmp_path / "groups"
    group_file.write_text("team: member\n")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    config = tmp_path / "apache.conf"
    config.write_text(
        f'ServerRoot "{tmp_path}"\nListen 127.0.0.1:{port}\nServerName localhost\n'
        + "".join(f'LoadModule {name}_module {modules}/mod_{name}.so\n' for name in required)
        + f'PidFile "{tmp_path}/httpd.pid"\nErrorLog "{tmp_path}/error.log"\n'
        + f'DocumentRoot "{docroot}"\n'
        + f'<Directory "{docroot}">\nAllowOverride AuthConfig\n'
        + 'AuthType Basic\nAuthName test\nAuthBasicProvider file\n'
        + f'AuthUserFile "{password_file}"\nAuthGroupFile "{group_file}"\nRequire all granted\n</Directory>\n'
    )
    source = tmp_path / "policy.yaml"
    source.write_text(yaml.safe_dump({"read": {"ldap-user": ["reader"]},
                                      "delete": {"ldap-user": ["deleter"], "ldap-group": ["team"]}}))
    monkeypatch.setattr(access, "get_ldap_path", lambda name: (
        ("group", "Require ldap-group CN=team,OU=Groups,DC=example")
        if name == "team" else ("user", f'Require user "{name}"')
    ))
    access.main([], source, docroot / ".htaccess", None)
    original_config = config.read_text()
    config.write_text(original_config.replace("</Directory>", f'Include "{docroot}/.htaccess"\n</Directory>'))
    subprocess.run([apache, "-t", "-f", str(config)], check=True, capture_output=True)
    config.write_text(original_config)
    monkeypatch.setattr(access, "get_ldap_path", lambda name: (
        ("group", 'Require group "team"') if name == "team" else ("user", f'Require user "{name}"')
    ))
    access.main([], source, docroot / ".htaccess", None)
    subprocess.run([apache, "-t", "-f", str(config)], check=True, capture_output=True)
    server = subprocess.Popen([apache, "-X", "-f", str(config)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=.1):
                    break
            except OSError:
                time.sleep(.05)
        else:
            pytest.fail("Apache did not start")

        def request(method, user):
            credentials = base64.b64encode(f"{user}:password".encode()).decode()
            req = urllib.request.Request(f"http://127.0.0.1:{port}/index.html", method=method,
                                         headers={"Authorization": f"Basic {credentials}"})
            try:
                with urllib.request.urlopen(req) as response:
                    return response.status
            except urllib.error.HTTPError as error:
                return error.code

        for method in ("GET", "HEAD", "DELETE", "PUT"):
            for user in ("reader", "deleter", "member", "other"):
                allowed = (method in ("GET", "HEAD") and user == "reader") or (
                    method == "DELETE" and user in ("deleter", "member")
                )
                assert (request(method, user) not in (401, 403)) == allowed, (method, user)
        source.write_text(yaml.safe_dump({"ldap-user": ["reader"]}))
        access.main([], source, docroot / ".htaccess", None)
        assert request("GET", "reader") == 200
        assert request("DELETE", "reader") in (401, 403)
        source.write_text(yaml.safe_dump({"delete": {"ldap-user": ["deleter"]}}))
        access.main([], source, docroot / ".htaccess", None)
        assert request("GET", "deleter") in (401, 403)
        assert request("DELETE", "deleter") not in (401, 403)
        source.write_text("{}")
        access.main([], source, docroot / ".htaccess", None)
        assert request("GET", "reader") in (401, 403)
        assert request("DELETE", "deleter") in (401, 403)
    finally:
        server.terminate()
        server.wait(timeout=10)
