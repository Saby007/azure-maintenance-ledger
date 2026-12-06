# Runbook

## Daily health

1. Open the Workbook -> **Executive summary**. The last line of the checklist reads *Data is up to date* when the collector has reported recently. Anything else means the numbers may be missing recent events: see the symptoms table.
2. The log alert `aml-stale-ingest` fires when a recurring collector has no `success`/`partial` run for 36 h (`servicehealth_events`, `inventory`, plus `vm_annotations` when enabled). The monthly public-PIR load and the one-time history backfills are not part of this check. Set `alertEmail` at deploy to create the action group.
3. Source-level detail (last success per source, PIR parse failures, subscriptions covered vs configured) is in the function `AzMaintenance_DataHealth()`: run it in the Log Analytics workspace, or see the DataHealth sheet of the quarterly report.

## Symptoms

| Symptom | Likely cause | Action |
|---------|--------------|--------|
| Source STALE | the hourly job failed or cannot reach ARG/GitHub/PyPI. Freshness limits: `servicehealth_events` 6 h, `vm_annotations` 12 h, `inventory` 36 h, `public_pirs` about 41 days; backfills have no limit | Container Apps job `aml-collect` -> Execution history (status Failed); console logs are in the workspace table `ContainerAppConsoleLogs_CL` (also `ContainerAppSystemLogs_CL`) when the diagnostic setting is in place. Check the job identity still has Reader. Re-run: `az containerapp job start -n aml-collect -g <rg>`, or locally `python -m collector.backfill --only arg,inventory` |
| First data takes long | bootstrap steps retry hourly (a role may still be propagating) | wait for the next :15 run; `AzMaintenanceIngestHealth_CL` rows with `source startswith "state:bootstrap"` show which steps finished |
| Execution `Failed` (exit code 1) within seconds of a new deployment, no rows in `AzMaintenanceIngestHealth_CL` | role assignments (Log Analytics Reader, Monitoring Metrics Publisher) not propagated yet | wait 5-10 minutes and start the job again; the hourly schedule also recovers. System logs: `ContainerAppSystemLogs` (a `PulledImage` line then `ContainerTerminated ... exit code '1'`) |
| `backfill_rest` / other step `failed` with `HTTP 403 AuthorizationFailed` | the job identity has no Reader on one of the subscriptions in `AML_SUBSCRIPTIONS` | `scripts\grant-reader.ps1 -ResourceGroup <rg> -HostSubscriptionId <id> -Apply`, or redeploy with the subscription in `additionalSubscriptionIds` |
| No `AzureActivity` ServiceHealth/ResourceHealth rows | export missing, or no events yet | `az monitor diagnostic-settings subscription list`; rows only arrive when a new event occurs. Backfill the last 89 days: `--only activity` |
| ARG returns 429 | > ~15 queries / 5 s | the client backs off automatically; re-run later |
| PIR count dropped to 0 | endpoint changed (undocumented) | use a manual import: `python -m collector.backfill --only pirs --pir-file my_pirs.csv` (columns date `MM/DD/YYYY`, title, tracking_id, text) |
| A PIR has `parse_status = unparsed` | new sentence style | add the window to `reference/pir_overrides.csv`, re-run `--only pirs` (overrides always win) |
| Availability looks too low | open Resource Health intervals | Resources page, status `Ongoing`; stale ones (> 3 days) are excluded automatically |
| Workbook query error | function missing or renamed | `python tools\run_kql_checks.py`; redeploy with `scripts\deploy.ps1` |

## Routine tasks

- **Backfill / re-ingest**: safe to repeat; rows are idempotent (`row_key`) and the functions deduplicate. `python tools\check_idempotency.py` proves it.
- **Change the taxonomy**: edit `reference/service_catalog.csv`, then `python tools\load_reference.py` (a new load replaces the previous one in `AzMaintenance_Catalog()`).
- **Planning ranges** are no longer shown in the Workbook or the report. The daily job still writes `AzMaintenanceForecast_CL`; `python -m collector.backfill --only forecast` recomputes it.
- **Regenerate the Workbook** after editing `kql/workbook/*.kql` or `tools/build_workbook.py`: `python tools\build_workbook.py` then `scripts\deploy.ps1`.
- **Quarterly report**: `python -m reporting.render_report --days 90`.
- **Cost check**: `scripts\cost-report.ps1` (billable GB from `Usage`, monthly estimate); flag anything above US$10/month.

## Deleting the data

Custom-table rows can be removed with the workspace purge API or by dropping the table; shorten retention (`retentionDays`) to age data out. Synthetic rows (`is_synthetic = true`) are harmless and filtered from every production function.
