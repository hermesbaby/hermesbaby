# Access-policy end-to-end test design

`test-access-policy.bats` exercises `python -m hermesbaby htaccess update .`
and `python -m hermesbaby html` in isolated temporary projects. It substitutes
a deterministic `pyad` module for directory lookup, then inspects the generated
`.htaccess` and `index.html`. The test still runs the actual CLI, configuration
loading, policy generator, and Sphinx build.

Run from the repository root with the project's development environment:

```sh
uv run --locked tests/e2e/bats/bin/bats tests/e2e/test-access-policy.bats
```

## Design and derivation

The cases are derived from the access-policy requirements using:

- **Equivalence partitioning:** legacy versus explicit read-only,
  combined read/delete, delete-only, and policies granting neither operation.
  Users and groups are represented in both the read and delete portions of the
  combined case.
- **Boundary and negative testing:** a missing delete section, an explicitly
  empty delete section, both operations empty, an unknown operation, a
  scalar in place of a principal list, and mixed legacy/explicit declarations.
- **Metamorphic comparison:** equivalent legacy and explicit policies must
  produce identical `.htaccess` files and access-information sections.
- **State-transition testing:** rebuild after changing a combined policy to
  delete-only, and after changing a read-only policy to an empty policy. These
  transitions check that stale permissions disappear from both outputs.
- **Security-oriented examples:** an HTML-like principal must be escaped;
  generated rules must not contain PUT authorization. An invalid update must
  not replace a previously generated policy.

## Coverage and triage

| Bats case | Observable coverage |
| --- | --- |
| Legacy and explicit read | Equivalent Apache and index output, read method, missing DELETE and PUT grants, existing link retained, delete denial displayed |
| Combined to delete-only | Read and delete methods, mapped delete group, no PUT grant, escaped principal, preserved link, and refreshed output after removing read |
| Mixed declarations | Actionable failure and preservation of the prior `.htaccess` |
| Empty operations | Empty delete does not grant DELETE; clearing both policies emits `Require all denied` and displays both denials after rebuilding |
| Unknown and malformed | CLI failure and diagnostics for an unknown operation and a non-list principal declaration, without creating an authorization file |

These are representative partitions, not the full Cartesian product of policy
shapes, principal names, operations, and errors. The expensive CLI/Sphinx
builds are reserved for distinct integration paths and security-relevant
transitions; finer parser combinations, unresolved principals, default-deny
rendering, group expansion, and PDF-template rendering are covered in
`tests/test_access_policy.py`. The existing `test-htaccess.bats` also checks
that a default `.htaccess` is emitted without a project policy.

The Bats tests verify generated directives rather than sending HTTP requests.
`tests/test_access_policy.py::test_apache_method_authorization` separately
checks Apache syntax and GET, HEAD, DELETE, and PUT decisions where Apache and
its modules are available, including an inherited permissive parent. It uses
a local group-file provider for membership decisions; neither suite exercises
a live LDAP directory, a deployed reverse proxy, real publication/deletion, or
the current visitor's LDAP membership. No numerical or exhaustive coverage
claim is made.
