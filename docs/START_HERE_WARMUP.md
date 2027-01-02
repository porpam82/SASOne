# SASOne warm-up

This brief is the first read for a new engineering session. The deterministic
runtime is the source of truth and the Docker test image is the supported
version of Python, LibreOffice and report tooling.

## v1.4 collectors and report history

The SAS Viya 4 native collector preview is available on `/collectors`. Historical versions within one installation can be compared from its report list. The v1.4 rollback point is `baseline/pre-v1.4-20270102`.

The current SAS 9.4 portable collector is v5.2.71. It recognizes custom middle-tier configuration from the selected level or its parent. The report binds web applications and public URLs to their configured owners and filters remote log destinations from local directory cells. The rollback point is `baseline/pre-sas94-wave3-20270101` at `0ee035c`. Run the specification and SDK gates sequentially. See the [engineering catalogue](SAS_KNOWLEDGE_BASE_ENRICHMENT_PLAN.md).

## Clone and verify

```sh
git clone https://github.com/porpam82/SASOne.git
cd SASOne
git checkout staging
git clone -c core.longpaths=true https://github.com/porpam82/sas-knowledge-base.git /tmp/sas-knowledge-base
scripts/test_in_docker.sh --full
```

On Windows, enable `core.longpaths` in Git and run the commands from PowerShell.
Docker Desktop must be running. Use WSL2 for the POSIX shell commands and
Playwright Chromium installation.

## Toolchain matrix

| Purpose | Supported path |
| --- | --- |
| Python, LibreOffice, Open XML dependencies | Docker via `scripts/test_in_docker.sh` |
| Minimal host tools | Docker, Git, POSIX `sh` |
| Browser verification | Playwright Chromium in the disposable test environment |

## Verification cheat sheet

```sh
scripts/test_in_docker.sh --focused
scripts/test_in_docker.sh --spec
scripts/test_in_docker.sh --openxml
scripts/test_in_docker.sh --full
sh -n collectors/sas94/*.sh
```

Playwright checks use a disposable `DATA_DIR`, both themes, English and
Portuguese, desktop and mobile viewports. Screenshots remain under diagnostics
only during review and are removed after the run.

## Infrastructure and branches

`main` deploys Production `sasone-prod` at `https://sasone.porpamtech.com`.
`staging` deploys `sasone-staging` at `https://sasone-staging.porpamtech.com`.
Coolify connects through the Cloudflare HTTP origin with the existing
`FORWARDED_ALLOW_IPS`, `viyadocsas-edge-https` label and external volume UID
`10001:10001`. The existing `/data` volume is retained. `db.init()` bootstraps
an empty data directory. `REQUIRE_EXISTING_DATA=true` forbids schema migration
at startup, so the SQLite schema remains version 5.

## Frozen contracts

| Contract | Requirement |
| --- | --- |
| JSON storage | `ENCODING_KEY` and `viyadocsas-*-v1` IDs remain unchanged |
| Collector archives | Preserve the internal `ficheiros/` layout |
| Compose | Keep `viya-reports`, `viya-reports-data`, `REQUIRE_EXISTING_DATA=true` and the Traefik label |
| Reports | Preserve approved Word templates, provenance, confidentiality and identity gates |
| Security | No runtime AI, customer constants, secret exports or weakened checks |

## Reading order

Active guidance starts with `AGENTS.md`, `docs/sas94/REPORT_RULES.md`,
`docs/sas94/ACCEPTANCE_MATRIX.md`, `HANDOVER.md`, and this file. Historical
checkpoints and prior release notes are supporting archive material only.
Dependabot and GitHub Secret Scanning are active repository controls.
