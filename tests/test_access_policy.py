import base64
import os
import shutil
import socket
import subprocess
import time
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
            return "group", 'Require ldap-group "CN=team,OU=Groups,DC=example"'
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
    assert "Deletion permissions (DELETE)</h3><p>Not permitted." in access.render_access_information(policy)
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
    assert "&quot;x&quot;" in rendered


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
        ("group", 'Require ldap-group "CN=team,OU=Groups,DC=example"')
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
    finally:
        server.terminate()
        server.wait(timeout=10)
