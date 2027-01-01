# SAS 9.4 Collector v5.2.70 — Quick start

Copy `SAS94_Collector_v5.2.70.tar.gz` to the SAS server, then run:

```sh
tar -xzf SAS94_Collector_v5.2.70.tar.gz
cd SAS94_Collector_v5.2.70
sh collect_sas94.sh
```

1. Select the tiers installed on this server. Option 7 is exclusive for Single Machine.
2. Accept or change the output directory.
3. Enter SASHome and the exact configuration level, such as `/opt/sas/config/Lev1`.
4. For Grid tiers, enter the PSS root when it is not auto-detected. LSF and Process Manager paths are resolved automatically.
5. Review the summary and confirm `Start collection? [Y/n]`.
6. Upload the generated `.tar.gz` package to SASOne.

The default directory is `SAS94-RESULTS_<tiers>`. Readable reports are
`reports/COLLECTION_REPORT.txt` and `reports/COMMANDS.txt`. Keep the package
private and preserve the optional `.sha256` file when supplied.

See [README.md](README.md) for collection scope, evidence handling, and limits.
