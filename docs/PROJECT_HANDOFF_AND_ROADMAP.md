# SASOne project handoff and roadmap

This document is the maintained starting point for a fresh clone. It describes the
verified SASOne baseline, safe operations, and the next engineering work without
including customer data, private evidence, credentials, or deployment secrets.

## Current production baseline

The current baseline is the SASOne platform on the `feature/viya4-support-recovered`
branch. The same source supports the following controlled workflows.

### SAS 9.4 Linux

- The `/collectors` portal builds and serves the dynamic `SAS94_Collector_v5.2.67`
  package from `collectors/sas94/`.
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

## Phase 2 backlog

Priorities below are engineering work for a future approved change window.

### High priority security and authentication

1. Make login username matching explicitly case-insensitive with a database
   `COLLATE NOCASE` policy and migration-safe indexes.
2. Use a dummy KDF verification for disabled or missing accounts to keep response
   timing comparable.
3. Move expensive Argon2 `HASHER.hash` work outside `BEGIN IMMEDIATE` transactions
   while retaining atomic account updates.
4. Review the `ADMIN_USERS` bootstrap override and document its operational limits.
5. Add `X-Frame-Options: DENY` and a restrictive `Permissions-Policy` where the
   browser compatibility review permits it.
6. Verify `FORWARDED_ALLOW_IPS` operationally against the actual Coolify proxy
   peer, including a trusted-header and spoofed-header check.

### Medium priority portal UX and reliability

1. Add an explicit installation Delete action with confirmation and immediate
   cleanup of failed-upload files.
2. Pass `request.state.lang` through `/status` so asynchronous errors use the
   selected language.
3. Align remaining Portuguese and English error messages and validation strings.
4. Add an Admin audit-log view with bounded retention and redaction.

### Medium priority tests and CI

1. Update legacy Viya and Portuguese collector expectations to the current English
   collector and portal rules.
2. Bring the full approximately 5,035-test suite to zero failures in GitHub
   Actions, keeping private-fixture skips explicit and documented.

### SAS 9.4 deferred engineering

1. Complete the `configuration_baseline.REFERENCES` implementation and its
   evidence contract.
2. Integrate the host-identity multi-machine gate into the final delivery check.
3. Measure and improve extraction and consolidation performance without changing
   evidence semantics or source isolation.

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
