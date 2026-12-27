# Git persistence blocker

Date: 2026-12-27
Repository: `/opt/viyadocsas`
Branch: `feature/viya4-support`

Git persistence and push are blocked. The official get-k8s-info TGZ requested for versioning contains credential material that is not sanitized. The artifact has not been staged, committed, or pushed.

## Confirmed sensitive content

The TGZ contains an explicit LDAP administrator password in the collected deployment configuration. It appears in these collected paths:

- `assets/site-config/vdm/generators/openldap-bootstrap-config.yaml`
- `kubernetes/dac/yaml/configmaps.yaml`
- `kubernetes/dac/yaml/sasdeployments.yaml`

The TGZ also contains license payload material under `versions/dac_license.txt`, including a license password field and a client certificate payload. These are restricted deployment/licensing data and are not suitable for a public Git branch.

The same TGZ includes Kubernetes secret/configuration exports and deployment logs. Structural references to Secret objects are not the blocker by themselves. The blocker is the confirmed unredacted credential material above.

## Affected artifact

- Source: `/opt/viya4-validation/collections/dac-disco-066254/get-k8s-info/CS0000000_20261227_121914.tgz`
- SHA-256: `81ba4bec6762467e07143818a978c3e585a13e6f228f4f7d59926cc411592a19`

The copy under `validation/viya4/dac-disco-066254/` is deliberately left uncommitted. It must not be published without an owner-approved sanitization process that preserves the original outside Git and produces a separately hashed sanitized derivative.

## Required resolution

1. Keep the original TGZ restricted outside the repository.
2. Revoke or rotate any credentials exposed by the collection, as appropriate for the laboratory environment.
3. Obtain explicit owner approval for a sanitization procedure and a new derivative artifact, or use an approved encrypted/private artifact store.
4. Re-run the confidentiality scan over the exact files to be versioned.
5. Only after the scan is clean should the two requested commits and branch push be attempted.

No Git reset, clean, destructive checkout, merge, deployment, cluster modification, Coolify modification, or push was performed.
