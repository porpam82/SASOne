# World Access Map specification

## Scope

The administrator view presents anonymous access counts in two independent
modes. Network origin uses the sanitized Cloudflare `CF-IPCountry` value from a
successful login. Team country uses the operator's optional country preference.
A network country can represent a corporate VPN gateway and may differ from the
operator's office country.

## Storage and privacy

Only an uppercase ISO 3166-1 alpha-2 code is retained. Missing, malformed,
`XX`, and `T1` values become `UNKNOWN`. Raw IP addresses, tokens, passwords,
private keys and certificates are never stored. Login country is placed in the
existing `audit_events.details` JSON object for `session.login`.

Preferences are stored per user in `DATA_DIR/preferences/<safe-user-id>.json`.
Writes use a temporary file, mode `0600`, `fsync`, and `os.replace`. The format
must remain compatible with `app.migrations.backup_data()` and
`validate_backup()`. No SQLite migration is permitted and schema version 5
remains current.

## Presentation

The administrator's Portal Adoption tab contains five aggregate KPIs and an
offline Robinson map. Country outlines come from the public-domain Natural
Earth 1:110m Admin 0 countries dataset, supplemented by 1:10m map units for
small territories. The inline SVG stores ISO codes and positions inside the
country shapes. Antarctica is omitted.

Network and team counts are ranked independently. Four blue shades indicate
relative activity within the selected mode. Only active countries have pins.
The ranked list and the map share a localized tooltip showing both counts.
Unattributed sessions appear in the ranking footer. Country preferences can
be managed in Settings. No external map services or tiles are requested.
