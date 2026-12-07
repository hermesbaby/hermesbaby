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
  delete-only, replacing a read-only policy with an empty policy, or removing
  the generated source `.htaccess` entirely. These transitions check that
  stale permissions disappear from both outputs.
- **Security-oriented examples:** an HTML-like principal must be escaped;
  generated rules must not contain PUT authorization. An invalid update must
  not replace a previously generated policy.

## Implemented Bats test cases

The IDs below identify the actual `@test` cases in `test-access-policy.bats`;
each uses the isolated project and mocked directory described above.

| ID | Bats test name | Inputs and steps | Expected results asserted |
| --- | --- | --- | --- |
| B1 | `legacy and explicit read policies produce identical output and deny DELETE` | Generate/build a legacy policy with user `alice` and group `Engineering`, then replace it with an equivalent explicit read policy and rebuild. | Generated `.htaccess` and index access section match; GET/HEAD is present, DELETE and PUT are absent; index labels, deletion denial and original link remain. |
| B2 | `combined and delete-only policies update the built index and Apache rules` | Generate/build a combined policy with read and delete users and groups, including an HTML-like read user; replace it with a delete-only user and rebuild. | Combined output contains both method branches and both unquoted LDAP group DNs, but no PUT; the index escapes the HTML-like name and retains the link. After rebuilding, read is absent, DELETE and `bob` are present, denial is displayed, and the old delete group is gone. |
| B3 | `invalid mixed policies fail without replacing existing authorization` | Generate a legacy policy, then attempt an update mixing a legacy user with an explicit delete section. | The update fails with a mixing diagnostic and the previously generated `.htaccess` is unchanged. |
| B4 | `empty operations deny access and remove previously generated grants` | Generate/build an explicit read user with empty delete, then replace it with empty read and delete sections and rebuild. | Initially GET/HEAD is present and DELETE absent; after clearing both, `Require all denied` replaces method directives, the old user disappears from the index, and two denial messages are shown. |
| B5 | `unknown operations and malformed principals fail with diagnostics` | Attempt updates with an unknown `write` section and with a scalar delete user instead of a list. | Each update fails with its respective diagnostic and does not create `.htaccess`. |
| B6 | `removing the source policy revokes existing grants on rebuild` | Build with read and DELETE grants and Sphinx hidden-asset exclusions, remove `web_root/.htaccess`, and rebuild into the same output directory. | The initial output policy matches the source while other hidden assets stay excluded. After removal, the output `.htaccess` denies all access without merging parent grants; both method branches and both index principals disappear. |

## Coverage matrix

Cells list the specific cases that directly assert the indicated outcome, not
every case in which it might incidentally occur. B2, B4, and B6 each have two
successive policy states; the descriptions above identify which state applies.
“Pytest” refers to `tests/test_access_policy.py`, not to an end-to-end Bats
assertion.

### Policy-state decision matrix

“Present” and “absent” refer to generated method directives, not observed HTTP
authorization. Each row is an implemented Bats policy state.

| State | Policy input | Read principals | Delete principals | GET/HEAD directive | DELETE directive | Expected index |
| --- | --- | --- | --- | --- | --- | --- |
| B1 legacy | Top-level keys | `alice`, `Engineering` | Missing | Present | Absent | Read and delete labels; deletion not permitted |
| B1 explicit | `read` only, equivalent principals | `alice`, `Engineering` | Missing | Same output as legacy | Same output as legacy | Same access section as legacy |
| B2 combined | `read` and `delete` | HTML-like user, `Engineering` | `alice`, `Maintainers` | Present; unquoted group DN asserted | Present; unquoted group DN asserted | Escaped user; both group names; original link |
| B2 updated | `delete` only | Missing | `bob` | Absent | Present | Denial message and `bob`; old `Maintainers` absent |
| B4 initial | `read` plus empty `delete` | `alice` | Empty | Present | Absent | `alice` and denial message |
| B4 updated | Empty `read` and `delete` | Empty | Empty | Absent | Absent | Two denial messages; old `alice` absent |
| B6 initial | `read` and `delete` | `alice` | `bob` | Present | Present | Both principals listed |
| B6 updated | Source `.htaccess` removed | Missing | Missing | Absent | Absent | Two denial messages; both old principals absent |

### Requirements traceability matrix

| Requirement / observable | B1 | B2 | B3 | B4 | B5 | B6 | Other coverage |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Legacy and explicit read outputs equivalent | ✓ | — | — | — | — | — | `test_legacy_and_explicit_read_are_equivalent` |
| GET/HEAD method branch | ✓ | ✓ | — | ✓ | — | ✓ | `test_method_branches`; Apache request test |
| DELETE method branch | — | ✓ | — | — | — | ✓ | `test_method_branches`; Apache request test |
| Read and delete LDAP group DNs emitted without surrounding quotes | — | ✓ | — | — | — | — | `test_ldap_resolution_and_quoting` also checks escaping of special characters; Apache syntax check |
| Missing or empty delete has no DELETE branch | ✓ | — | — | ✓ | — | ✓ | `test_method_branches`; Apache legacy request test |
| Delete-only has no read branch | — | ✓ | — | — | — | — | `test_method_branches`; Apache delete-only request test |
| Empty policy explicitly denies | — | — | — | ✓ | — | — | `test_method_branches`; Apache empty-policy request test |
| Root authorization policy is copied despite hidden-asset exclusions | — | — | — | — | — | ✓ | — |
| Missing source policy replaces previous grants with default denial | — | — | — | — | — | ✓ | `test-htaccess.bats` covers a fresh build without a policy |
| No PUT method directive | ✓ | ✓ | — | — | — | — | `test_method_branches`; Apache PUT request test |
| Index access labels | ✓ | — | — | — | — | — | `test_sphinx_page_context_preserves_existing_content` |
| Index denial message | ✓ | ✓ | — | ✓ | — | ✓ | `test_sphinx_page_context_preserves_existing_content` |
| Escaped policy text and preserved existing link | — | ✓ | — | — | — | — | `test_sphinx_build_renders_access_information` |
| Incremental rebuild removes stale policy text | — | ✓ | — | ✓ | — | ✓ | `test_sphinx_build_renders_access_information` |
| Mixed policy rejected without replacing output | — | — | ✓ | — | — | — | `test_invalid_policies` (rejection) |
| Unknown operation and malformed list rejected | — | — | — | — | ✓ | — | `test_invalid_policies` |
| Real HTTP method decisions / parent authorization | — | — | — | — | — | — | `test_apache_method_authorization` (when Apache is available) |
| Live LDAP membership | — | — | — | — | — | — | Not covered |

## Triage and limitations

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
