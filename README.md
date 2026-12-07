<!---
################################################################
#                                                              #
#  This file is part of HermesBaby                             #
#                       the software engineer's typewriter     #
#                                                              #
#      https://github.com/hermesbaby                           #
#                                                              #
#  Copyright (c) 2024 Alexander Mann-Wahrenberg (basejumpa)    #
#                                                              #
#  License(s)                                                  #
#                                                              #
#  - MIT for contents used as software                         #
#  - CC BY-SA-4.0 for contents used as method or otherwise     #
#                                                              #
################################################################
-->

# HermesBaby

The Software and Systems Engineers' Typewriter

Meant to be the authoring environment to get our work done.

## Purpose

## Using HermesBaby to Enable Docs-as-Code in Corporate Environments

HermesBaby provides a curated toolbox and clean command-line interface that operationalizes the Docs-as-Code approach across engineering organizations. It is designed to simplify both the **authoring experience for engineers** and the **integration into corporate environments** — including CI/CD, documentation portals, and internal security policies.

For document authors, HermesBaby makes Docs-as-Code accessible:

- Projects are scaffolded from templates in seconds.
- Authoring happens in the same environment used for code development.
- Build, preview, and publish commands are cleanly separated and easy to use.
- Kconfig-based configuration offers clarity and traceability without clutter.

At the same time, HermesBaby is built for integration at scale:

- It works seamlessly with **CI pipelines** and version-controlled repositories.
- It supports **custom toolchains** and validates external dependencies automatically.
- It installs and configures required build tools, linters, and extensions — even in headless or air-gapped environments.
- It ensures predictable and compliant deployments via SSH-based publishing and access control via `.htaccess`.

HermesBaby doesn't just promote structured authoring — it makes documentation **controllable**, **auditable**, and **cyber-secure**. Its infrastructure-aware design allows teams to:

- Verify toolchains before use.
- Lock down deployment keys and paths.
- Comply with internal policies and regulatory requirements.

By lowering the barrier to entry for engineers while raising the bar on control and compliance, HermesBaby bridges the cultural and technical gap between **grassroots Docs-as-Code practices** and **enterprise-grade documentation workflows**.

See also: [«Article» Engineering Mechatronic Product Lines using the Docs-as-Code Approach](https://basejumpa.github.io/blog/2025-08-Docs-As-Code-In-Engineering)

## Installation

While it's possible to install it globally via `pip`, it's recommended to install it via `uv tool` to keep your system clean and tidy since `hermesbaby` brings many Python packages with it.

```bash
python3 -m pip install uv
uv tool update-shell

uv tool install hermesbaby
```

Using `pipx` is common as well  :

```bash
python3 -m pip install pipx
pipx ensurepath

python3 -m pipx install hermesbaby
```

You update it later via:

```bash
uv tool update hermesbaby
```

respectively, in case you work with `pipx`:

```bash
python3 -m pipx upgrade hermesbaby
```

## First usage

Close the gaps by installing the missing tools. You may use the help hermesbaby gave you to do so.

Beside `hermesbaby` there is a second, shorter alias:

```bash
hb
```

Check environment for prerequisites

```bash
hb tools check
```

Start your first new virtual piece of writing

```bash
hb new --list-templates
hb new --template hello some_dir
cd some_dir
hb html-live
```

CTRL-C.

Start editing

```bash
git init .
code .
```

Click Statusbar / html-live

Apply changes to some `docs/*/index.md` ... and so on.

Happy coding specifications ;-) "

## Access to published documentation

`hb htaccess update <project-directory>` resolves the principals in the
project's configured `htaccess.yaml` and writes `docs/web_root/.htaccess`
(the source directory can be configured). Re-run it after changing the policy,
then rebuild and deploy the documentation. The generated index shows the
configured policy, not the current visitor's LDAP membership. Principals that
cannot be resolved are omitted from Apache authorization.

Existing policies remain valid and grant **read only** (GET and HEAD):

```yaml
ldap-user:
  - alice
ldap-group:
  - Engineering
```

For independent read and DELETE permissions, use the same principal keys
inside operation sections:

```yaml
read:
  ldap-user:
    - alice
    - bob
  ldap-group:
    - Engineering
delete:
  ldap-user:
    - alice
  ldap-group:
    - Documentation-Maintainers
```

Users and groups within an operation are alternatives. A missing, null, or
empty operation denies that operation; in particular, legacy and read-only
policies never grant DELETE. Delete access does not imply read access, and
neither policy grants PUT. Do not mix top-level legacy principal keys with
`read` or `delete`. Older HermesBaby versions do not understand the new
format. Optional group expansion continues to describe the read groups only.

The generated directives require Apache 2.4 with the appropriate authentication
and authorization modules and an existing LDAP/authentication configuration.
Apache must allow `AuthConfig` overrides for the published directory. The
generated `AuthMerging Off` prevents the parent directory's authorization
from being combined with this policy. Administrators must ensure that no
more-specific directory, file, location, or other server configuration
overrides or combines the policy to grant additional methods, and that the
generated `.htaccess` is deployed to every applicable document tree.
If `web_root/.htaccess` is absent, an HTML rebuild replaces any previous output
`.htaccess` with a deny-all policy.
Custom `.htaccess` files are not interpreted as HermesBaby policies and do not
produce access information on the index.

## Development and Testing

### Release dependencies

Tagged releases are built and published by `.github/workflows/test_build_package_publish.yml`.
The release build runs `uv run --locked python scripts/build_release.py` with an
empty `dist/` directory. It exports the universal runtime dependency set from
`uv.lock` using `uv export --locked`, excluding development groups, and inserts
the exact versions and environment markers into a temporary source distribution.
Both the published source distribution and wheel are built from that metadata.
Normal development and lockfile generation continue to use the dependency ranges
in `pyproject.toml`.

Before publishing, the workflow compares both artifacts' dependency metadata to
the lock export and installs the wheel in a clean environment to check every
applicable version and the CLI. The same build and validation run in the
non-release packaging workflow. To run the validation locally after a release
build, use:

```bash
HERMESBABY_RELEASE_DIST=dist uv run --locked pytest tests/test_release_package.py
```

Update and commit `uv.lock` before a release; a stale lock or an export that
cannot be represented as exact registry requirements fails the build.

### Running End-to-End (E2E) Tests

The E2E tests are written using [BATS](https://github.com/bats-core/bats-core). To run them manually, ensure you have [uv](https://docs.astral.sh/uv/) installed and run `uv sync --all-groups`.

```bash
# Enable the virtual environment:
uv sync --all-groups
# Set up the development environment after you have cloned the repository:
# a) Windows (in git-bash):
source ./.venv/Scripts/activate
# b) Linux / macOS:
# source ./.venv/bin/activate

# Enter the TDD-Loop:
# 1) Run not all tests but the tests focussing on the feature you want to implement, e.g. for bibliographies:
cd "$(pwd -P)" # Necessary in git-bash on Windows
uv run tests/e2e/bats/bin/bats tests/e2e/test-bibliographies.bats -x --show-output-of-passing-tests
# 2) edit your files
code .
# Go to 1) and repeat until you are happy with the implementation.

# After the 2nd run, you can compare the outputs with using Beyond Compare:
bcomp tests/data/bibliographies/out_1 tests/data/bibliographies/out &

# After you are done, you can run all tests to check if everything is fine:
uv run tests/e2e/bats/bin/bats tests/e2e/ -x
```
