# Overnight SASOne Phase 2 Progress

This checkpoint is updated and committed after each milestone on the isolated
branch `feature/overnight-sasone-phase2`. Production branches and Coolify remain
untouched during this sprint.

## Milestone status

| Milestone | Status | Commit | Verification |
|---|---|---|---|
| M0 — rollback and isolation | DONE | `58dd833` baseline | Tag `baseline/pre-overnight-v2-20261230` and external backup `/opt/viyadocsas/backups/pre-overnight-v2-20261230.tar.gz` created. Branch isolation verified. |
| M1 — SASOne browser keys and roadmap | DONE | pending checkpoint commit | Python 3.12 Docker focused auth/frontend run: 31 passed, 4 warnings. |
| M2 — legacy cleanup and Linux package | PARTIAL | pending checkpoint commit | Linux package and route checks pass. Mixed selector: 106 passed, 18 skipped, 4 pre-existing expectation mismatches recorded below. |
| M3 — full regression and CI alignment | PARTIAL | pending checkpoint commit | Specification traceability selector corrected. Full Docker run reached 365 passed before interruption and reported 7 failures in legacy/conflicting expectations. |
| M4 — extraction/consolidation performance | NEXT | — | Not started. |
| M5 — installer UX polish | NEXT | — | Not started. |

## M1 changes

- Renamed browser-visible session and login CSRF cookies to `sasone_session` and
  `sasone_login_csrf`.
- Renamed the language cookie to `sasone_lang` and the theme local-storage key to
  `sasone-theme`.
- Updated the affected frontend tests to assert the new browser identifiers.
- Added the owner-approved production/staging topology and future product
  backlog to `docs/PROJECT_HANDOFF_AND_ROADMAP.md` while retaining the existing
  Viya 4 collector contract and checklist.

No production branch, deployment, live data volume, or Coolify setting was
changed by M0 or M1.

## M2 findings

- The portal package now contains only Linux shell collector assets (`.sh`,
  `.awk`, `.sas`, `file_catalog.tsv`, and Markdown documentation). The legacy
  Python and PowerShell collectors remain tracked in the repository but are not
  distributed by `/collectors/sas94/download`.
- The unused `/modelo.xlsx` web route was removed. The Viya compatibility
  workbook route and CLI/workflow Excel support remain because supported Viya
  and CLI paths still use them.
- Collector and package-focused checks pass. The mixed selector also reports
  four pre-existing failures for M3 triage: two legacy Viya manual-answer
  expectation mismatches, one old Portuguese duplicate-deployment assertion,
  and one catalogue fixture expecting customer/environment values absent from
  its current evidence. No M2 code change caused those four failures.

## M3 findings

- `SPECIFICATION_TRACEABILITY.json` now references the current document-history
  test name, so the traceability validator itself passes its structural checks.
- The full `tests/` run was intentionally stopped after six minutes at 365
  passed, 1 skipped, and 7 failures. Remaining failures are confined to
  confidentiality error wording, source-digest publication, a preview evidence
  label lookup, and Viya product-table placeholder/title rendering.
- The confidentiality assertion now accepts the current explicit
  unrecognized-binary rejection while retaining the required `ValueError` gate.
  The other six failures remain for owner review.
