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

The map is a self-hosted static SVG with no external scripts, fonts or CDN
requests. CSP remains `default-src 'self'`. The administrator-only interface
has an accessible toggle for Network origin (IP / VPN) and Team country /
office, a keyboard-focusable summary table, and light and dark theme variables.
Counts are aggregated and never expose installation names or customer values.
