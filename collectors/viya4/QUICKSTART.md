# Quick start

Extract the download and run inside its directory.

```sh
sh collect_viya4.sh
sh collect_viya4.sh --namespace viya --context staging --non-interactive --output viya.tgz
```

Upload the TGZ on New installation. Supply optional local sources with
`--deployment-dir DIR`, `--project FILE.zip`, `--ark-dir DIR`, or
`--setinit FILE`. Review manifest/sources.json before delivery. Sanitized
supplementary files under supplementary/ can be uploaded separately to their
respective portal attachment fields. Existing output files are preserved.
