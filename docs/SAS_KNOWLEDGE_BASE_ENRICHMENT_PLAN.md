# SAS 9.4 engineering catalogue · v1.3.1

## Delivered in v1.3.1

* **Custom middle tier.** The v5.2.70 collector matches the current level or its numeric LevN child case-insensitively while preserving literal paths. The file catalogue covers custom WAS instance names, Geode instance properties, GemFire configuration, top-level Apache fragments and Metadata startup option variants. Both discovery modes use the same matcher. Original copies, credential stores and per-user restricted options are excluded. Section 4.1.8 accepts a custom definition key when the installed product, Metadata dependency, owning host and logical server definition agree.
* **Public product links.** Chapter 9 can use a registered application context and explicit backend port, a matching Apache route and a connector's explicit external scheme, name and port. A neighbouring custom Apache fragment requires a matching include. Configuration, capture, host, level, context and virtual-host boundaries constrain the join. The internal URL remains available in the evidence. The typed Environment Manager console keeps its recorded address.
* **Host-local log destinations.** Section 4.1.6 omits network-share paths and destinations attributed to another host from the visible location cells. Source coordinates and omitted rows remain available for review. Existing host-bound destinations and filename patterns retain their approved presentation.

The two real report sets were generated sequentially on both the rollback and release code. The single-server PDF remained at 64 pages and the three-archive client PDF at 81. Highlighted Word text matched the rollback for both, and each DOCX passed identity, document and both Office SDK validations. The synthetic SDK gate passed 24 checks. The Wave 3 tables below describe the v1.3 planning baseline. The three delivered items above supersede the corresponding catalogue, URL and log opportunities for the covered cases.

## Decision summary

Review baseline `6135cc5`, private research revision `d62ea8d9673794d291e85234783948bc1e904beb`.
The Phase 1 coverage percentages describe `4543f592`. They cannot measure this release. The Phase 2 summary, handover, backend, collector, authentication, architecture, inheritance, roadmap, security and limitations reports were read alongside the implementation recommendations and the original evidence audits. The research audited 56 manuals. Of 97 proposed backend detections, 60 have sufficient existing source families and 37 depend on collection coverage. DET-084 can use existing sources.

| Work | Implementation and verification |
|---|---|
| Credential collection | `cf228f9` changes the AWK source screen, shell discovery guard, PowerShell configuration reader and file walker. Credential stores, SiteMinder host configuration and manual content scripts are rejected. Bounded option lists preserve SSPI and TLS file locations while removing credential operands. Version 5.2.69. |
| Server confidentiality | In the same commit, `app/redaction.py` projects compound key assignments, structured fields and encoded SAS values. The SAS parser excludes credential-shaped fields. 130 focused Docker cases passed. All 24 declared P2-25 synthetic markers were exercised through filename exclusion plus the faithful two-file AWK screen, with zero leaks. Native Windows execution requires separate verification. |
| Authentication | `8837d09` projects whitelisted observations from verified original sources in `shell_collection.py` and `authentication.py`. Core PAM, directory and SSPI observations remain separate. Deployed SASLogon descriptors, valves, JAAS and CAS properties feed instance- and capture-scoped classifications. A bypass-group reference does not establish membership. The owner default remains yellow without corroboration. |
| Architecture | `architecture.py`, `deployment.py`, `topology.py` and `evidence.py` separate observed machines, scheduler capacity, configuration and source ownership. Live busy hosts remain eligible, zero slots are excluded. Static LSF members and limits are observations. SWO exports require corroboration, TKGrid requires LASR evidence, and SMP requires an explicit invocation. Additional axes are in deployment evidence. Configuration response records link a home and level only within one source. |
| Shared paths and ports | The consolidation index groups identical content by observed NFS/SMB export, relative path and digest, retaining all original capture references. A deeper local mount shadows its shared parent. GPFS without a verified common filesystem identifier remains unresolved. Section 4.1.7 already used file ports in the base. Source host and endpoint are independent after shell adaptation. |
| URLs and diagrams | Existing `web_routes.py` already consumes proxyName using exact route and ownership corroboration. `product_urls.py` adds named environment descriptor links and registry references for exact independently owned URLs. Dense diagnostic previews use the flexible renderer. Published diagrams preserve a single picture and may scale modest excess height to 1900 units with a readable type floor. |
| Verification | Backend suites passed in groups of 110 and 157, with overlapping cases. They include host identity, Word, anonymous and named endpoints, original import, capacity, no-evidence fallback and cross-capture isolation. These counts do not measure clinical or operational accuracy. |
| Web | `1bc8728` provides the missing remove translation behind the existing template call, removes the map height cap and adjusts narrow topbar spacing. Eight frontend tests passed. Chromium exercised eight routes × two widths × two languages × two themes. |

## Wave 3 · configuration baseline and precedence

`app/platforms/sas94/configuration_baseline.py` has an empty REFERENCES tuple and a dimensioned comparison engine. Baseline comparisons remain owner-deferred. Prepare independently licensed server-side reference records for each exact release, update, platform, component, role and relative path. Retain the source hash, manual section, normalization version and explicit property or XML element. The two candidate artifacts are shipped `web.xml.orig` and `application.properties.orig`. Compare only with the corresponding deployed SASLogon source. Sample settings and installed customer copies cannot seed the reference set. The research reports do not supply a single authoritative byte-identical pair covering all releases.

The documented default form configuration has the web login security constraint commented. SAS Logon MFA is disabled in the default configuration. A 30-minute HTTP session timeout and a 12-hour SSO ticket lifetime describe different mechanisms. SAS Java families are 7 through M5, 8 at M6–M7, 11 at M8 and 21 at M9, with a z/OS 31-bit exception. Record the observed executable and version before describing an installation. YEARCUTOFF changes from 1926 through M6 to 1940 from M7. The example systemd 420-second timeout has no standing as a factory default.

**Foundation precedence, strongest first** applies only to the same option and configuration context.

1. Restricted configuration, including rstropts and rsasv9.cfg.
2. Session-modifiable SAS OPTIONS in executed program or autoexec.
3. Invocation arguments and SAS_OPTIONS.
4. Explicit -CONFIG input chain in application order.
5. Application-context sasv9_usermods.cfg.
6. Application-context sasv9.cfg.
7. Deployment/server sasv9_usermods.cfg.
8. Deployment/server sasv9.cfg.
9. SASROOT installation usermods.
10. SASROOT or applicable NLS sasv9.cfg.
11. Compiled defaults.

Track include order, scope, restrictions and whether a setting is session-modifiable. Higher-ranked OBJECTSERVERPARMS replaces the full string. TLS SSLMODE suppresses subordinate cipher/minimum settings when applicable. Leave unresolved the manual disagreement on SSLCIPHERLIST versus SAS_SSL_CIPHER_LIST. Before implementing rules, rebuild the research master parameters (168 affected), recurate maintenance ranges, repair 101 inverted precedence chains, remove Foundation precedence from unrelated components and replace 69 unjustified absence claims with UNKNOWN.

## Fourteen enrichment proposals within the approved Word structure

B means backend processing of already available evidence. C means a narrowed collector delta is needed for additional coverage. Risk reflects the cost of a false attribution in a delivered report. A target cell is an opportunity, not permission to change headings, semantics or captions.

| ID | Chapter and table | Additional insight and minimum evidence | Work | Risk |
|---|---|---|---|---|
| MRC-001 | 4.1.7 · T17/T25/T39/T51 | Distinguish configuration, owning endpoint and observed listener. Current file-port integration is present. Add listener corroboration only for the same host, protocol and capture. | B | Medium |
| MRC-002 | 4.1.1 · T11 and repeated General Summary | Describe evidenced web provider. Keep core host/PAM credentials and database authentication outside this row. Extend validated descriptor/valve combinations and preserve the yellow review default. | B + C008 for missing files | High |
| MRC-003 | 4.1.10 · T20/T27/T41/T54 | Resolve actual service identity, explicit operands and instance-specific dependencies via startup source and runtime account evidence. Extend SWO and PM coverage. | B + C007 for units | High |
| MRC-004 | 4.1.9 · T19/T26/T40/T53 | Record source and value of a verified change from a release-matched baseline. Keep inferred reasons blank. | B after baseline approval | High |
| MRC-005 | Cover Deployment and 3.4 inline image | Distinguish physical machines, HA, suite isolation and scheduler type. Metadata/compute/WAS sources need host attribution. Keep the approved cover vocabulary. | B + C004/007 for missing markers | High |
| MRC-006 | 7.1 · T58 LASR worker row | Identify worker names from TKGrid host lists and independently evidenced head/worker roles. SMP requires explicit evidence. | B + C009 if outside roots | High |
| MRC-007 | 3.3.1 · T09/T10 site blocks | Compare commercial entitlement, configured LSF validity and runtime results independently. Extend SPD/Federation only through LicenseData and applicable groups. | B + scoped C009 | High |
| MRC-008 | Ch. 8 · T59 | Attribute actual balancer members, spawner and WAS redundancy separately. Require more than a single member to describe redundancy. | B + C004 | High |
| MRC-009 | 4.1.4 · additional configuration files table | Show active TLS, authentication, messaging and scheduler files with owning product and location. | B + C004/008 | Medium |
| MRC-010 | 4.1.8 · T18/T52 | Associate deployed web applications with the exact WAS instance. Existing WAR-path inventory is usable. Extend named-instance coverage without unpacking payloads. | B + C004 | Low |
| MRC-011 | 4.1.3 · T13/T30/T44 | Correlate hotfix registry IDs and timestamps with safe installer status counters. An error count does not establish installation or rollback. | B for existing counters | Medium |
| MRC-012 | 4.1.6 · T16/T24/T38/T50 | Distinguish file directories from remote, system and non-file appenders in scoped logging configs. Keep non-paths outside file-location cells. | B | Medium |
| MRC-013 | Ch. 9 · T60 | Corroborate public and internal application endpoints using registered owner, context, connector and proxy. Keep aliases literal. | B + C004 for Apache paths | High |
| MRC-014 | 6.1 · T56 | Attribute recorded users to actual SAS usage. Configuration flags and authentication domains alone cannot establish OS identity or group membership. | B for verified metadata, optional Tier 6 otherwise | High |

## Wave 3 · collector work remaining

In `file_catalog.tsv`, generalize the **instance segment only** from Web/WebAppServer/SASServer* to Web/WebAppServer/* within existing allowlisted suffixes. Cover Web/gemfire/, Web/geode/instances/*/gemfire.properties, Web/WebServer/conf/*.conf, and */MetadataServer/sasv9*.cfg including sasv9_nocluster.cfg. Exercise a custom instance, nested LevN, inactive backup, symlink and unrelated directory under both walkers.

| Delta | Scope and operational value | Security and release boundary |
|---|---|---|
| COL-DELTA-002 | Resolve parent-of-LevN and case handling consistently across catalogue rules. Current code special-cases Backup/BackupServer.ini. Test generality on existing file families. | No new file types or unrestricted recursive roots. |
| COL-DELTA-003 | Project public certificate metadata and a family-filtered package inventory for SAS, TLS, databases and schedulers. | Reject any private-key block before openssl. Never open private containers or supply keytool -storepass. |
| COL-DELTA-004 | Extend narrow middle-tier/config paths and restricted-options metadata. Keep native-find and portable walkers equivalent. | Exclude *.orig, bound rstropts/users/* and collect qualifying JAR names only. |
| COL-DELTA-005 | Preserve unrestricted-versus-listed privilege distinction with a bounded POSIX projection. | Preserve only star flag and pseudonymous identity. Block raw adminUsers.txt and trustedUsers.txt. |
| COL-DELTA-006 | Filter Windows service Parameters by owning SAS, Platform, Tomcat, Grid, PostgreSQL or Apache service. Record mapped DriveType=4 and ReparsePoint metadata for shared path attribution. | Apply PS screening before projection. Do not follow reparse targets or enumerate arbitrary registry branches. |
| COL-DELTA-007 | Collect bounded host and mount evidence, FIPS state, env names and owning service definitions. Prefer /proc/mounts with AIX/Solaris equivalents. | SAS/Grid/PG/Apache unit names only, scrub unit/fstab assignments. sysctl and ld.so inventory is secondary. |
| COL-DELTA-008 | Explicit already-exploded descriptor basenames, approved INIs, including DET-082 outputgen.ini for applicable releases. | Gate ODBC on verified INI screening. No WAR/EAR unpacking, no *.orig or initial instruction files. |
| COL-DELTA-009 | Opt-in evidenced SPD site, Studio config and SWO_SHARED_DIR roots. | Veto .sassl/loc data-mount walks. Defer automatic Hadoop, TNS_ADMIN and Content Assessment roots. |

## Wave 4 · tests, coverage and optional evidence

| Audit | Regression work still worth doing |
|---|---|
| AUD-TST-001 | Exercise real web descriptors, no-evidence yellow, cross-instance and conflicting providers in rendered General Summary. |
| 002 | Assert merged file/Metadata port ownership through full DOCX generation and validation. |
| 003 | Replace mocked acceptance paths with staged final bytes where practical. |
| 004 | Extend the new credential tests to every delivery path and native PowerShell. |
| 005 | Prove effective service accounts using real PID/user evidence with negative controls. |
| 006 | Exercise scheduler role attribution through collected wide and legacy bhosts formats. |
| 007 | Replace host-specific OS group assumptions with controlled account evidence. |
| 008 | Exercise supported XML/INI families through shell packaging and re-import. |
| 009 | Drive physical diagrams from the collector with busy, submit-only and shared hosts. |
| 010 | Compare exact-level and parent-root discovery under both walkers. |
| 011 | Isolate POSIX tty, termios, pty and fcntl imports for Windows collection of pytest. |
| 012 | Distinguish absent private test inputs from successful independent acceptance. |
| 013 | Add native Windows filesystem and Registry fixtures covering junctions, drives and filtering. |
| 014 | Assert the report consumer for each scoped XML projection. |
| 015 | Use realistic filenames and namespaces for positive and unrelated-schema negatives. |
| 016 | Connect certificates and eligible runtime probes to asserted consumers. |
| 017 | Keep Viya and 9.4 collector test identities unique across platforms. |
| 018 | Add a full process/metadata import case alongside isolated discovery mocks. |

The old synthetic verifier accepted garbage expectations and classified NON_GRID by substring. Repair Track B to compare required positive and negative observations, owning host and exact source. Rebuild P2-05/09/12/13 and use Windows long-path traversal for all 54 previously hidden files. Separate independent regression evidence from test-harness self-consistency. P0 synthetic leak verification used real AWK and the changed-marker environment. Neither synthetic nor LibreOffice results confer native Word approval.

Keep optional *.sasxreg, read-only Metadata, PROC OPTIONS and PROC SETINIT in Tier 6. Validate scope, local Foundation installation and sanitization before enablement. Metadata objects and runtime values remain unknown without their respective evidence. Freeze the legacy Python collector pending a compatibility/deprecation notice. The supported POSIX entry remains the standalone sh script.

## Owner decisions before changes to accepted output

| Decision | Potential benefit | Cost or conflict and current disposition |
|---|---|---|
| Service Definitions versus Service Created | Restores original heading wording | Later accepted report, TOC and validation use the owner amendment. Preserve it until an explicit coordinated change. |
| Blank, N/A or UNKNOWN versus yellow SAS Authentication | Could distinguish non-web and unobserved machines | Approved provisional default and operator review remain authoritative. Core auth does not establish the web provider. |
| Numbering of authentication modes | Standard catalogue could simplify support | Final summary calls modes 6–8 trusted/custom/OAuth, while the domain report calls them client certificate/WebSEAL/SiteMinder. Use named, evidenced features. Agree on a taxonomy before publishing numbered modes. |
| Bilingual missing values and internal uncertainty terms | Better operator explanations | Preserve template language and yellow gaps. Put collection diagnostics in review metadata. |
| Clear split-run yellow or cell shading | Could remove obsolete review emphasis | Can remove intentional provisional, JVM or missing-data highlighting. Require exact range tests, protected-cell negatives and native Word review. |
| Split, shrink or simplify dense architecture | Could support larger installations | Single legible inline image is approved. Retain overflow review where fitting would compromise type or omit hosts. |
| Populate baseline references and custom change reasons | Enables repeatable drift detection | Owner deferred baselines. Require independently reviewed, release-specific originals and supported precedence. No customer default inference. |
| Report wording, LSF/SID, users and privileges | Could explain more configuration | C01–C29, V8 licence precedence, key withholding, actual service endpoints and OS membership rules govern. No new headings, speculative accounts, media-derived licences or field relabelling. |

## Ten next investments

Scores are engineering estimates. Impact, effort and risk each use 1–5, with 5 highest. Priority score is impact × (6 − effort) × (6 − risk). Ties favor work that unlocks other evidence.

| Rank | Deliverable and completion check | Impact | Effort | Risk | Score |
|---:|---|---:|---:|---:|---:|
| 1 | C002 general catalogue matching with two-walker equivalence | 5 | 2 | 1 | 100 |
| 2 | Full export/import credential matrix including native Windows, no canary in any derivative | 5 | 2 | 2 | 80 |
| 3 | C004 instance and Geode path fixtures with retained-copy negatives | 4 | 2 | 2 | 64 |
| 4 | Registered environment/owned endpoint comparison in final T60 cells | 4 | 2 | 2 | 64 |
| 5 | Realistic negative controls in Track B and long-path completeness | 5 | 3 | 2 | 60 |
| 6 | C007 filesystem identity, nested GPFS and mixed layout evidence | 5 | 3 | 3 | 45 |
| 7 | Service/listener/jfd corroboration by host, process and capture | 5 | 3 | 3 | 45 |
| 8 | MRC-010 and MRC-012 projection-to-Word parity | 4 | 3 | 3 | 36 |
| 9 | Extend auth combinations and conflicting instance/capture review | 5 | 4 | 3 | 30 |
| 10 | Curate release-matched baseline samples and Foundation precedence, subject to owner approval | 5 | 4 | 4 | 20 |

The backend recommendation set also proposes OS resource-limit and install-log counters in operator review, context-aware Apache include resolution, Tomcat 10 TLS configuration and disambiguation of external PostgreSQL. Existing service_runtime, hotfixes, environment_licences, component_ports and web_routes supply reusable attribution logic. Future work should test those current consumers before expanding collection. Live AD, IdP, TLS, entitlement activation or failover require independent evidence.

**Source register.** Research locators are the ten named Markdown reports under 12-Swarm-Deep-Research/12-Final-Reports/markdown, and 11-Implementation-Recommendations/{backend,collector,reporting,testing,roadmap}. Pattern checks refer to 06-Application-Audit/data-protection-auditor; report slots to reporting-auditor/MISSING_REPORT_CONTENT; domain conflicts to authentication-architect/DOMAIN_OVERVIEW. Phase 1 cross-checks use 07-Coverage-Analysis/{coverage_matrix,backend,collector,architecture}. The research checkout is private and is not distributed in SASOne.

## Real report comparison

Generated DOCX and PDF from identical read-only inputs under the rollback and release code using the same Docker image. The single-server PDF has 64 pages and the three-archive client PDF has 81 pages in both builds. Both final documents passed machine identity and validate_document, with zero Office 2010 and Microsoft 365 SDK errors. Both are valid drafts. Each has exactly one additional yellow paragraph relative to rollback, the approved SAS Authentication default. A component setting previously displaced that default. The other highlighted paragraphs have identical text multiset hashes. PDF cell inspection verified the label and yellow background. No private inputs, output bytes or identifying values are included here.

The Wave 2 follow-up narrowed the legacy provider selector and corrected the outdated component-property unit expectation to match the owner rule. The test retains the component observation and checks the yellow fallback. A separate PID/executable test covers the Process Manager daemon. All 42 focused follow-up cases passed.

The first full staging specification run (#53182669357) exposed two additional regressions. A hyphen inside an example Kubernetes pod name looked like a credential option, which invalidated Viya template provenance. A supplemental SAS collection without repeated OS evidence duplicated an already identified host and its editable Word rows. The correction requires a token boundary for a credential option and uses the same consolidation key across compatible captures. All 156 focused cases passed, including the eight CI failures. The 24 synthetic Open XML checks passed. Both real bundles were regenerated on each side of the correction, with identical page counts and yellow paragraph text multisets. Machine identity, document validation and both SDK targets passed on each output.
