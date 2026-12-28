# Viya 4 handover

## Current branch

Development continues on `feature/viya4-support-recovered`.

## Relevant commits

- `a08e132` reads deployment asset metadata.
- `6b25a88` validates supplemental license metadata.
- `38417f3` integrates the deployment package as a supplemental source.
- `a9220f5` preserves provenance for supplemental source conflicts.

## Real end-to-end validation

The private validation used the following restricted artefacts without adding
them to the repository.

- `project.zip`
- `dac-disco-066254.zip`

The deployment asset established order `9D3W6Q`, cadence `lts`, version
`2026.09`, and release `20261224.1798150949175`. The ARK runtime collection
established namespace `dac`. ARK remains the runtime source when available.
Deployment package and license values remain supplementary. Conflicts are kept
in `review` alternatives and are never selected implicitly.

The private DOCX and PDF passed their integrity checks. No secret, JWT payload,
certificate, token, or operational evidence was published.

Private artefact hashes are recorded for controlled review.

- DOCX `b28f28d796869c042af858f6fd3f1ff6184a69b7a01f5dd7620825bf535d0b05`
- PDF `81e762294f802081c8ac369b1427425817ca45fba4971c514ebd1af659062296`

The private artefacts are located at
`/tmp/viya4-private-e2e-20261227T235232Z/out5`.

## Restricted material

The following remain outside Git and publication outputs.

- `project.zip`
- `license.jwt`
- certificates
- TGZ files
- logs
- private DOCX and PDF files
- operational evidence

The approved report template may contain generic documentary references to
file extensions. These references do not represent retained files or secrets.

## Official documentation catalogue confirmation

On 2026-12-28, the official SAS collection APIs confirmed that Viya `2026.09`
is LTS for both documentation collections. The official identifier is `v_080`
for both collections.

- `sasadmincdc` uses `https://go.documentation.sas.com/doc/en/sasadmincdc/v_080/`.
- `itopscdc` uses `https://go.documentation.sas.com/doc/en/itopscdc/v_080/`.

The catalogue records `lts: true` for both entries. The API response hashes are
stored in the catalogue `source_sha256` fields. The identifier was read from
the official API and was not derived from a date.

## Operating boundaries

The deployment package cannot replace ARK runtime namespace evidence. Declared
Contour configuration is not presented as active runtime state. Customer and
product values from a license remain under review until the required validation
is complete.
