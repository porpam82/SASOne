# SASOne project handoff and roadmap

This document is the maintained starting point for a fresh clone. It describes the
verified SASOne baseline, safe operations, and the next engineering work without
including customer data, private evidence, credentials, or deployment secrets.

## Current production baseline

Production follows `main` and Staging follows `staging`. The pre-v1.3 rollback tag is
`baseline/pre-kb-wave1-2-20270101`. The [engineering catalogue](SAS_KNOWLEDGE_BASE_ENRICHMENT_PLAN.md)
tracks the v1.3 SAS 9.4 implementation, outstanding collection and backend opportunities, and owner decisions.

### Target production and staging topology

The planned canonical production endpoint is `https://sasone.porpamtech.com`
deployed from `main`, backed by the isolated `sasone-prod-data` volume and its
R2 backup policy. Staging and QA will use `https://sasone-staging.porpamtech.com`
from the `staging` branch and the separate `sasone-staging-data` volume, with
Cloudflare Access enabled when the owner requires an additional gate. The GitHub
The canonical repository identity is `porpam82/SASOne`. The owner-approved
GitHub and Coolify cutover keeps the production branch and persistent data
volume unchanged until the interactive infrastructure migration is complete.

### SAS 9.4 Linux

- The `/collectors` portal builds and serves the dynamic `SAS94_Collector_v5.2.68`
  package from `collectors/sas94/`. Human-readable output directories and reports
  are English while the internal `ficheiros/` archive contract is unchanged.
- Interactive collection supports Single Machine, Multi-Tier, Grid, additional
  nodes, and combined roles while preserving the evidence schema, archive layout,
  read-only probes, hashes, and legacy command-line compatibility.
- Portal identity can be supplied after collection. Consolidation remains
  deterministic and keeps source scope, host identity, provenance, and deferred
  answers separate.
- DOCX and PDF generation is deterministic. Final bytes are validated and their
  SHA-256 digest is retained through publication and download.
- Backup Option B removes a redundant local-vault row when a common vault is
  configured, while retaining local-vault evidence when no common vault exists.
- Application Server Context matching is generic and evidence-based. Synthesized
  parent directories without observed context-level files do not create fabricated
  report rows.
- Grid `ObjectSpawner.sh` purpose is reported only when same-host, same-capture
  Grid evidence corroborates the local configuration.

### SAS Viya 4

The portal accepts a `get-k8s-info` collection and a questionnaire. `Environment`
is required for new installations and is shown on the Page 1 cover when supplied.
Customer logo handling, standardized environment-aware filenames, deterministic
DOCX/PDF generation, confidentiality controls, and validation gates remain in
place. Existing installations without the newer environment answer continue to
load with their stored evidence and unresolved-field rules.

### Web portal and authentication

The portal is available in English and Portuguese, with Light and Dark themes.
Migration 5 provides Admin and Installer accounts and role controls in `/settings`.
The Admin-only `/business-case` area contains the interactive workflow and ROI
calculator. The application keeps a strict self-hosted CSP with no inline scripts
or styles on affected pages.

## Environment and operations cheat sheet

Set production variables explicitly in Coolify. Values below are names and safe
baseline expectations, not secrets.

- `DATA_DIR=/data`
- `REQUIRE_EXISTING_DATA=true`
- `COOKIE_SECURE=true`
- `FORWARDED_ALLOW_IPS` set to the trusted Traefik/Uvicorn proxy peer IPs or
  CIDRs. The Compose default is `127.0.0.1`. Verify the value against the real
  reverse-proxy peer in Coolify. Cloudflare edge ranges alone are not the Docker
  peer connected to Uvicorn.
- `ADMIN_USERS` set to the approved administrator usernames. Keep the value out of
  source control and operational logs.
- Other deployment values should follow `.env.example` and the locked runtime
  configuration. Never commit a populated `.env` file.

### Python 3.12 Docker tests

Run tests from the project root in the project Python 3.12 image. A representative
focused run is:

```bash
docker compose run --rm app python -m pytest -q \
  tests/test_sas94_*.py tests/test_frontend*.py
```

Use the CI selectors in `.github/workflows/regression.yml` for the full matrix.
The host Python version is not an acceptance environment.

### SQLite migrations

Stop all writers, take a verified backup, then run the migration module against
the mounted data directory:

```bash
docker compose run --rm --no-deps app \
  python -m app.migrations migrate --backup-dir /data/backups \
  --writers-stopped
```

Confirm the backup, migration output, ownership, and application health before
restarting the service. Never run a migration against an unknown live volume.

### Health check

```bash
curl --fail --silent --show-error https://<portal-host>/health
```

A healthy response is HTTP 200 with `{"status":"ok"}`. The current Coolify
application deploys from `feature/viya4-support-recovered`. Switch it to `main`
only after owner approval in the Coolify UI and after the two branches have been
verified at the same commit.

## Phase 1 completed

The Phase 1 hardening baseline is complete. SASOne now includes Collector `v5.2.68`
with English human-facing output, case-insensitive login lookup, constant-work
checks for disabled accounts, Argon2 hashing outside SQLite write transactions,
an explicit `ADMIN_USERS` override, complementary browser security headers, and a
CSP-safe installation Delete workflow. Failed pre-queue uploads are cleaned up,
status polling follows the selected language, authentication errors are translated,
Admin settings show a bounded global audit view, and secondary JSON downloads use
English filenames.

## Phase 2 backlog: legacy cleanup and CI alignment

1. Remove unused Excel `.xlsx` routes and code after confirming no supported
   questionnaire workflow depends on them.
2. Separate legacy `collect_sas94.py` and `Collect-SAS94.ps1` from the Linux
   distribution path without breaking documented compatibility interfaces.
3. Align the remaining legacy tests and Portuguese collector expectations with the
   current English UI and collector output so the full suite is green.

## Phase 3 backlog: native SAS Viya 4 collector

Build `collectors/viya4/collect_viya4.sh`, distribute it through
`/collectors/viya4/download` with a checksum, and keep the complete 18-path input
contract and 17-step implementation/test checklist below intact.

## Phase 4 final backlog: automated quality and security CI

Add Ruff, ShellCheck, Bandit, and pip-audit to CI. Enable Dependabot and secret
scanning, and evaluate CodeRabbit review automation. Complete the deferred SAS 9.4
engineering items for `configuration_baseline.REFERENCES`, host-identity
multi-machine gate integration, and extraction/consolidation performance without
changing evidence semantics.

## Overnight Phase 2 verification

The isolated overnight branch completed the browser-key rebrand, Linux-only collector packaging, and display-only installer notices. Read-only SAS 9.4 profiling on copied inputs measured 168.350 seconds to load the single-server archive and 189.999 seconds to load the three client archives before the optimization attempt. The optimized branch measured 169.718 seconds and 195.400 seconds respectively, plus 96.680 seconds for single-server consolidation and 53.568 seconds for client consolidation. These timings are observational only. A complete before/after DOCX equivalence run was not completed, so no performance improvement or document-equivalence claim is made.
Focused verification after the notice and sanitation changes passed 11 frontend/UX tests and 55 SAS 9.4 evidence/provenance tests with 1 expected skip. The full offline specification runner was started in a network-disabled Python 3.12 container but interrupted before completion because the linked suite exceeded the available session window. Its result is therefore not reported as passed.

## Future product backlog

The following owner-approved ideas are ordered for future planning after the
current hardening and cleanup work.

1. Add a Report Readiness panel with missing-server detection and a stale-
   collector notice before delivery.
2. Save reusable SAS team member profiles in `/settings`.
3. Add GDPR controls to purge raw inputs after delivery with configurable
   30, 90, or 180 day retention.
4. Add Version Delta comparison for upgrades, hotfixes, and licence changes.
5. Add a real anonymous usage KPI card to `/business-case`.
6. Integrate a deterministic SAS 9.4 technical knowledge base sourced from the
   approved SAS documentation set. Initial targets are automatic Web
   Authentication and SSO `jaas.config` detection, expanded deterministic
   Custom Configuration reason mappings, and collector noise reduction.
7. Build the native SAS Viya 4 collector described below.
8. Complete CI quality and security automation with Ruff, ShellCheck, Bandit,
   pip-audit, Dependabot, secret scanning, branch protection, optional
   CodeRabbit review, and Coolify uptime alerts.

## Official Phase 2 TODO: native SAS Viya 4 collector

The native collector will produce a bounded archive that matches the existing
reader contract. The 18 input contract entries are:

1. `versions/{namespace}_cadence.txt` for cadence and version.
2. `versions/{namespace}_order.txt` for the SAS order number.
3. `versions/kubernetes.txt` for Kubernetes/OpenShift versions.
4. `kubernetes/clusterwide/json/namespaces.json` for namespace identity.
5. `kubernetes/clusterwide/json/nodes.json` for node readiness, roles, zones, and
   provider IDs.
6. `kubernetes/{namespace}/json/routes.json` for routes and TLS metadata.
7. `kubernetes/{namespace}/json/ingresses.json` for ingress URLs and TLS metadata.
8. `kubernetes/{namespace}/json/podtemplates.json` for SAS Work mounts.
9. `kubernetes/{namespace}/json/pods.json` for CAS disk-cache mounts.
10. `kubernetes/{namespace}/json/casdeployments.json` for CAS resources.
11. `kubernetes/{namespace}/json/deployments.json` for deployed SAS components.
12. `kubernetes/{namespace}/json/serviceaccounts.json` for observed service
    accounts.
13. `kubernetes/{namespace}/exec/*sas-bootstrap-config_kv_read.txt`, restricted
    to the allowlisted Consul LDAP keys for host, port, bind User DN, users base
    DN, and groups base DN.
14. `.get-k8s-info/get-k8s-info.log` for the recorded deployment directory.
15. `reports/kviya-report_{namespace}.txt` for the collected report fields,
    including customer, author, environment, TLS mode, and platform values.
16. `assets/kustomization.yaml` plus `assets/**/license.jwt` or
    `assets/**/*_license.jwt` for deployment context and bounded licence facts.
17. Supplementary `project.zip` uploads containing validated `site.yaml`,
    `kustomization.yaml`, and `license.jwt` members. The server treats rendered
    projects as review candidates until an operator selects a compatible one.
18. Supplementary `proc setinit` text plus paired Viya ARK attachments named
    `viya_deployment_report_*.html` and `viya_deployment_report_data_*.json` for
    separately retained licence and deployment summaries. These sources are never
    executed and are bounded and sanitised before report use.

The implementation checklist is:

1. Confirm the Kubernetes test-cluster access method and the supported SAS Viya
   cadence before writing the collector.
2. Define `SASViya4_Collector` archive versioning, checksum output, and a stable
   top-level manifest.
3. Capture namespace, cluster-wide, namespace-scoped, and execution outputs into
   a temporary directory with restrictive permissions.
4. Collect the version files and the `kviya-report_{namespace}.txt` report.
5. Collect the required cluster-wide JSON resources.
6. Collect the required namespace JSON resources.
7. Export only the allowlisted Consul LDAP keys and redact credentials and tokens.
8. Capture `kustomization.yaml` and bounded licence JWT metadata without exposing
   signatures or private material.
9. Optionally collect paired Viya ARK HTML/JSON files and PROC SETINIT output,
   preserving each source separately.
10. Record source paths, collection time, byte counts, status, and SHA-256 for
    every captured file.
11. Emit explicit missing, inaccessible, and partial statuses so parser support
    cannot gate capture.
12. Apply the same archive size, member-count, path-traversal, and symlink checks
    used by the server importer.
13. Produce a deterministic `.tgz` with no executable hooks, retained secrets, or
    temporary files.
14. Add shell syntax, redaction, archive-layout, checksum, and fixture tests.
15. Add an end-to-end test against a sanitized Kubernetes fixture covering missing
    resources, LDAP allowlisting, licence handling, and ARK pairing.
16. Publish the archive and checksum through `/collectors/viya4/download` only
    after the version and compatibility tests pass.
17. Verify the portal upload, questionnaire, environment-aware cover, DOCX/PDF
    validation, and health check in a disposable test data directory.

The collector must remain read-only against Kubernetes, preserve evidence and
source boundaries, and never execute collected project files.

## v1.2 planning pointers

The warm-up workflow is documented in `docs/START_HERE_WARMUP.md`. World Access
Map design is in `docs/ACCESS_WORLD_MAP_SPEC.md`. The private knowledge-base
gap catalog and Tier A/Tier B boundary are in
`docs/SAS_KNOWLEDGE_BASE_ENRICHMENT_PLAN.md`. Dependabot and Secret Scanning are
active GitHub controls.
