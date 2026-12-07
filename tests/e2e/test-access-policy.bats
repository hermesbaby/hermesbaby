#!/usr/bin/env bats

load "test_helper/load.bash"

setup() {
    PROJECT_ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
    export PYTHONPATH="$BATS_TEST_TMPDIR/mock:$PROJECT_ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
    mkdir -p "$BATS_TEST_TMPDIR/mock" "$BATS_TEST_TMPDIR/project/docs"
    cat > "$BATS_TEST_TMPDIR/mock/pyad.py" <<'EOF'
from types import SimpleNamespace

class ADUser:
    @staticmethod
    def from_cn(name):
        if name in ("Engineering", "Maintainers"):
            return None
        return SimpleNamespace(dn="CN=" + name + ",OU=Users,DC=example")

class ADGroup:
    @staticmethod
    def from_cn(name):
        return SimpleNamespace(dn="CN=" + name + ",OU=Groups,DC=example")

aduser = SimpleNamespace(ADUser=ADUser)
adgroup = SimpleNamespace(ADGroup=ADGroup)
EOF
    cd "$BATS_TEST_TMPDIR/project"
    cat > docs/index.md <<'EOF'
# Existing document

[Original link](https://example.com/)
EOF
}

@test "legacy and explicit read policies produce identical output and deny DELETE" {
    cat > docs/htaccess.yaml <<'EOF'
ldap-user: [alice]
ldap-group: [Engineering]
EOF
    run python -m hermesbaby htaccess update .
    assert_success
    cp docs/web_root/.htaccess "$BATS_TEST_TMPDIR/legacy"
    run python -m hermesbaby html
    assert_success
    assert_file_contains out/docs/html/index.html 'Read permissions (GET/HEAD)'
    assert_file_contains out/docs/html/index.html 'Deletion permissions (DELETE)'
    assert_file_contains out/docs/html/index.html 'Not permitted\.'
    assert_file_contains out/docs/html/index.html 'Original link'
    assert_file_contains out/docs/html/.htaccess 'Require method GET HEAD'
    assert_file_not_contains out/docs/html/.htaccess 'Require method DELETE'
    assert_file_not_contains out/docs/html/.htaccess 'Require method PUT'
    sed -n '/<section class="hermesbaby-access-policy">/,/<\/section>/p' out/docs/html/index.html > "$BATS_TEST_TMPDIR/legacy-index"

    cat > docs/htaccess.yaml <<'EOF'
read:
  ldap-user: [alice]
  ldap-group: [Engineering]
EOF
    run python -m hermesbaby htaccess update .
    assert_success
    run cmp "$BATS_TEST_TMPDIR/legacy" docs/web_root/.htaccess
    assert_success
    run python -m hermesbaby html
    assert_success
    sed -n '/<section class="hermesbaby-access-policy">/,/<\/section>/p' out/docs/html/index.html > "$BATS_TEST_TMPDIR/explicit-index"
    run cmp "$BATS_TEST_TMPDIR/legacy-index" "$BATS_TEST_TMPDIR/explicit-index"
    assert_success
}

@test "combined and delete-only policies update the built index and Apache rules" {
    cat > docs/htaccess.yaml <<'EOF'
read:
  ldap-user: ['<img src=x onerror="x">']
  ldap-group: [Engineering]
delete:
  ldap-user: [alice]
  ldap-group: [Maintainers]
EOF
    run python -m hermesbaby htaccess update .
    assert_success
    run python -m hermesbaby html
    assert_success
    assert_file_contains out/docs/html/.htaccess 'Require method GET HEAD'
    assert_file_contains out/docs/html/.htaccess 'Require method DELETE'
    assert_file_contains out/docs/html/.htaccess 'Require ldap-group CN=Engineering,OU=Groups,DC=example'
    assert_file_contains out/docs/html/.htaccess 'Require ldap-group CN=Maintainers,OU=Groups,DC=example'
    assert_file_not_contains out/docs/html/.htaccess 'Require method PUT'
    assert_file_contains out/docs/html/index.html '&lt;img'
    assert_file_not_contains out/docs/html/index.html '<img src=x'
    assert_file_contains out/docs/html/index.html 'Engineering'
    assert_file_contains out/docs/html/index.html 'Maintainers'
    assert_file_contains out/docs/html/index.html 'Original link'

    cat > docs/htaccess.yaml <<'EOF'
delete:
  ldap-user: [bob]
EOF
    run python -m hermesbaby htaccess update .
    assert_success
    run python -m hermesbaby html
    assert_success
    assert_file_not_contains out/docs/html/.htaccess 'Require method GET HEAD'
    assert_file_contains out/docs/html/.htaccess 'Require method DELETE'
    assert_file_contains out/docs/html/index.html 'Not permitted\.'
    assert_file_contains out/docs/html/index.html 'ldap-user: bob'
    assert_file_not_contains out/docs/html/index.html 'Maintainers'
}

@test "invalid mixed policies fail without replacing existing authorization" {
    cat > docs/htaccess.yaml <<'EOF'
ldap-user: [alice]
EOF
    run python -m hermesbaby htaccess update .
    assert_success
    cp docs/web_root/.htaccess "$BATS_TEST_TMPDIR/previous"
    cat > docs/htaccess.yaml <<'EOF'
ldap-user: [alice]
delete:
  ldap-user: [bob]
EOF
    run python -m hermesbaby htaccess update .
    assert_failure
    assert_output --partial 'Do not mix legacy'
    run cmp "$BATS_TEST_TMPDIR/previous" docs/web_root/.htaccess
    assert_success
}

@test "empty operations deny access and remove previously generated grants" {
    cat > docs/htaccess.yaml <<'EOF'
read:
  ldap-user: [alice]
delete: {}
EOF
    run python -m hermesbaby htaccess update .
    assert_success
    run python -m hermesbaby html
    assert_success
    assert_file_contains out/docs/html/.htaccess 'Require method GET HEAD'
    assert_file_not_contains out/docs/html/.htaccess 'Require method DELETE'
    assert_file_contains out/docs/html/index.html 'ldap-user: alice'
    assert_file_contains out/docs/html/index.html 'Not permitted\.'

    cat > docs/htaccess.yaml <<'EOF'
read: {}
delete: {}
EOF
    run python -m hermesbaby htaccess update .
    assert_success
    run python -m hermesbaby html
    assert_success
    assert_file_contains out/docs/html/.htaccess 'Require all denied'
    assert_file_not_contains out/docs/html/.htaccess 'Require method'
    assert_file_not_contains out/docs/html/index.html 'ldap-user: alice'
    run grep -c 'Not permitted\.' out/docs/html/index.html
    assert_success
    assert_output '2'
}

@test "unknown operations and malformed principals fail with diagnostics" {
    cat > docs/htaccess.yaml <<'EOF'
read: {}
write: {}
EOF
    run python -m hermesbaby htaccess update .
    assert_failure
    assert_output --partial 'Unknown operation or setting: write'
    assert_file_not_exist docs/web_root/.htaccess

    cat > docs/htaccess.yaml <<'EOF'
delete:
  ldap-user: alice
EOF
    run python -m hermesbaby htaccess update .
    assert_failure
    assert_output --partial 'delete.ldap-user must be a list'
    assert_file_not_exist docs/web_root/.htaccess
}

@test "removing the source policy revokes existing grants on rebuild" {
    cat > docs/conf.py <<'EOF'
def exclude_hidden_assets(app, config):
    config.exclude_patterns.extend([".[!.]*", "**/.[!.]*"])

app.connect("config-inited", exclude_hidden_assets)
EOF
    cat > docs/htaccess.yaml <<'EOF'
read:
  ldap-user: [alice]
delete:
  ldap-user: [bob]
EOF
    run python -m hermesbaby htaccess update .
    assert_success
    touch docs/web_root/.hidden-asset
    run python -m hermesbaby html
    assert_success
    assert_file_not_exist out/docs/html/.hidden-asset
    run cmp docs/web_root/.htaccess out/docs/html/.htaccess
    assert_success
    assert_file_contains out/docs/html/.htaccess 'Require method GET HEAD'
    assert_file_contains out/docs/html/.htaccess 'Require method DELETE'
    assert_file_contains out/docs/html/index.html 'ldap-user: alice'
    assert_file_contains out/docs/html/index.html 'ldap-user: bob'

    rm docs/web_root/.htaccess
    run python -m hermesbaby html
    assert_success
    assert_file_contains out/docs/html/.htaccess '^AuthMerging Off$'
    assert_file_contains out/docs/html/.htaccess '^Require all denied$'
    assert_file_not_contains out/docs/html/.htaccess 'Require method'
    assert_file_not_contains out/docs/html/index.html 'ldap-user: (alice|bob)'
    run grep -c 'Not permitted\.' out/docs/html/index.html
    assert_success
    assert_output '2'
}
