---
status: accepted
---

# Use BATS for system and end-to-end verification

## Context

HermesBaby already has a BATS suite that verifies the public command-line interface
and its generated artifacts without depending on Python implementation details.
The rewrite must preserve useful regression scenarios and verify native behavior
on Windows, Linux, and macOS. GitHub-hosted Windows runners provide Git for Windows
Bash via the documented `shell: bash` workflow setting; WSL is not required.

## Decision

- Use pytest for unit and integration verification.
- Use BATS for black-box system and end-to-end verification of the public
  commands, exit codes, diagnostics and generated artifacts.
- Retain the existing BATS regression scenarios through the rewrite. Do not
  remove or weaken assertions merely to pass on a different platform.
- Execute the complete suite on Linux, Windows (Git Bash with native Windows
  Python) and macOS. Provision platform-specific rendering tools as needed.
- Treat missing prerequisites and unexpected test skips or failures as
  verification gaps; record them rather than claim cross-platform acceptance.

The existing vendored BATS distribution is retained for this increment.
Externalizing it or updating its version is a separate engineering decision.

## Consequences

The test infrastructure has two complementary frameworks. Bash and native
renderer availability are verification prerequisites. GNU/BSD tool behavior,
path conversion, line endings, and filesystem behavior must be addressed
without hiding product failures. Cross-platform acceptance requires observed
successful runs on all three platforms; the presence of a CI matrix alone
does not establish that acceptance.

The tag-triggered publishing workflow remains unchanged pending acceptance of
the expanded CI verification.

## References

- [GitHub Actions shell configuration](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idstepsshell)
- [Existing BATS tests](../../../tests/e2e)
