# SAS Knowledge Base enrichment plan

This evidence-backed audit was run against the read-only snapshot at KB commit
`4543f592e06791a9817dfdebf7f29693a60ebc45`. The FTS5 index is
`04-Extracted-Documentation/indexes/sas_docs_fts5.db`, with supporting coverage
matrices under `07-Coverage-Analysis/` and specialist findings under
`12-Swarm-Deep-Research/`. The private repository is never copied into SASOne.

## Gap catalogue

| Domain | Current SASOne coverage | Remaining review |
| --- | --- | --- |
| Authentication and SSO | `general_summary.py` preserves a provisional SAS Authentication value; collected web configuration and selected authentication facts are available | KB FTS5 finds JAAS in `bimig_9.4.pdf` p45, `bisag_9.4.pdf` p513, and SASLogon in `biov_9.4.pdf` pp60/64. Runtime corroboration is now deterministic. SAML/OIDC/Kerberos/IWA/LDAP/PAM remain evidence-specific. |
| Key and custom configuration | Current report maps selected `sasv9_usermods.cfg`, autoexec, setenv, Object Spawner and web files with source hashes | KB coverage matrix reports 86 items, 9 FULL, 58 PARTIAL, 17 MISSING. Highest-confidence gaps are active BackupServer.ini classification and OLAP `server=` parsing from already-collected files. |
| Grid and HA | Grid roles, LSF and Process Manager evidence | KB architecture matrix calls for corroborated Metadata clustering, multi-member web pools and cache locator joins. |
| TLS and ports | Certificate, truststore and endpoint inventories | FTS5 finds truststore guidance in `biig_9.4.pdf` pp28, 144–145. Existing files support deterministic truststore and connector evidence, while new probes remain deferred. |
| Performance and OS | JVM, WORK, UTILLOC, memory and selected limits | FTS5 finds ulimit guidance in `biig_9.4.pdf` p25, `sasstudioag.pdf` p31 and `hostunix_9.4.pdf` p501. Current capture preserves source files but does not infer uncollected settings. |
| Database and backup | Database and deployment evidence | KB backend finding BMP-001 identifies active `LevN/Backup/BackupServer.ini` as incorrectly treated like a retained vault copy. This is a Tier A parser classification fix. |
| Operations | Logging, mail, scheduling and licensing fields | FTS5 finds SMTP guidance in `biig_9.4.pdf` pp108, 160 and `bimig_9.4.pdf` p96. Collector noise and missing probes are separated below. |

## Rollout matrix

| Tier | Impact | Effort | Risk | Implementation |
|---|---:|---:|---:|---|
| A1 | High | Low | Low | Corroborated JAAS/SASLogon/web-auth detection. Implemented in `general_summary.py`, preserving the yellow default when absent. |
| A2 | High | Low | Medium | Correct active `BackupServer.ini` versus timestamped vault classification. Existing files only. |
| A3 | Medium | Low | Low | Preserve safe OLAP `server=` attributes in the parser and map them to custom configuration. |
| A4 | Medium | Medium | Medium | Retain non-heap JVM and TLS flags already parsed from setenv evidence. |
| B1 | High | Medium | Medium | Add read-only probes for locale-specific NLS configuration and Environment Manager files. |
| B2 | High | Medium | High | Add explicit cache locator, truststore and multi-member web connector probes. |
| B3 | Medium | Medium | Medium | Add OS-level ulimit/sysctl/nsswitch/PAM probes with source hashes. |

Tier A changes must remain deterministic, source-attributed, and customer-neutral.
Tier B requires a future collector version and owner review before capture changes.

Collector noise recommendations are POSIX-safe and deferred. Keep the existing
English v5.2.68 prompts and mandatory SASHome/SASConfig/LevN validation. Any
future redaction expansion must preserve safe sibling flags and exclude known
credential files before archive creation. Customer values and private evidence
remain outside the repository publication path.
