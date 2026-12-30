# SAS Knowledge Base enrichment plan

This plan records the required read-only comparison against the private
`sas-knowledge-base` repository. The repository was not copied into SASOne.
The audit must run from a disposable `/tmp/sas-kb-audit` clone and must be
removed afterward.

## Gap catalogue

| Domain | Current SASOne coverage | Remaining review |
| --- | --- | --- |
| Authentication and SSO | Collected configuration and deterministic report fields | Corroborate JAAS, SASLogon, SAML/OIDC, Kerberos, IWA, LDAP and PAM evidence |
| Key and custom configuration | Existing parser and source provenance | Rank `sasv9_usermods.cfg`, autoexec, setenv, Object Spawner, Metadata, web.xml and httpd evidence |
| Grid and HA | Grid roles, LSF and Process Manager evidence | Cross-check HA and Metadata clustering joins |
| TLS and ports | Certificate and port inventories | Identify truststore and endpoint gaps |
| Performance and OS | JVM, WORK, UTILLOC and selected limits | Review memory, sysctl, nsswitch, PAM and ulimit coverage |
| Database and backup | Database and deployment evidence | Map ACCESS, ODBC/JDBC, WIP and backup vault gaps |
| Operations | Logging, mail, scheduling and licensing fields | Reduce collector noise and classify failing probes |

## Rollout matrix

**Tier A** uses files already collected by Collector 5.2.68. Candidate wins are
corroborated web authentication detection and deterministic custom-configuration
rules with positive, negative and cross-host tests. **Tier B** requires new
read-only probes and remains deferred until owner review.

No collector or report rule is changed by this planning document. Customer
values and private evidence remain outside the repository publication path.
