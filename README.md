# Azure Maintenance Ledger

A low-cost utility, deployed in the customer's own tenant, that keeps a **durable ledger** of Azure Service Health events, Resource Health downtime and public Azure PIRs, separates **planned from unplanned** and **exposure (event window) from downtime (resource unavailable)**, and reports **observed availability** from Resource Health and the resource inventory.

Azure itself only keeps 90 days to 1 year. The ledger keeps 730 days by default. Front end: an Azure Workbook plus a quarterly static HTML/XLSX report.

> Figures are evidence from history, not a forecast, an SLA assessment or a guarantee. Read [docs/method.md](docs/method.md) and the caveats below before quoting numbers.

## One-click deployment

[![Deploy to Azure](https://aka.ms/deploytoazurebutton)](https://portal.azure.com/#create/Microsoft.Template/uri/https%3A%2F%2Fraw.githubusercontent.com%2FSaby007%2Fazure-maintenance-ledger%2Fmain%2Finfra%2Fazuredeploy.json)

Click the button, sign in, pick the subscription and a region, review the parameters and select **Review + create**. One deployment creates, in your own subscription:

| What | Detail |
|------|--------|
| Resource group | `rg-azure-maintenance-ledger` (name is a parameter) |
| Log Analytics workspace + 9 custom tables | dedicated, 730-day retention, 0.5 GB/day cap |
| Direct DCR | Logs Ingestion API endpoint, no DCE |
| 10 KQL functions + the **Azure Maintenance Ledger Workbook** | eight tabs; open it from Azure Monitor -> Workbooks |
| Container registry (Basic) | holds the collector image, built **once** at deployment from this repository by a registry task; pulled with a user-assigned identity that has only `AcrPull` (no admin user, no keys) |
| Collector: Container Apps Job (hourly) | runs that image; managed identity, **no storage account**, no Application Insights, no GitHub or PyPI access at run time |
| Roles | Reader on the subscription, Monitoring Metrics Publisher on the DCR, Log Analytics Reader on the workspace |
| Activity Log export | ServiceHealth + ResourceHealth to the new workspace (diagnostic setting `aml-export`) |
| Stale-ingest alert | optional email via `alertEmail` |

The collector job runs hourly at :15 UTC. Its first runs load the service catalog, public PIRs, the Service Health history (365 days through REST), the Resource Health history (89 days), the resource inventory and VM annotations; a step that fails (for example a role still propagating) is retried at the next run. Afterwards each task runs when due (Service Health on every hourly run, so open incidents show within the hour; inventory daily; VM annotations every 5 h; PIRs monthly; planning ranges daily). **Expect data in the Workbook within about 90 minutes of the deployment finishing**; until then the Executive summary says it is waiting for the first data collection.

Requirements: **Owner** on the subscription (or Contributor plus User Access Administrator), because the template creates role assignments, and the `Microsoft.App`, `Microsoft.ContainerRegistry`, `Microsoft.Insights`, `Microsoft.ManagedIdentity` and `Microsoft.OperationalInsights` resource providers registered (they are on by default in most subscriptions). The subscription must allow Azure Container Registry tasks (they are not available on free or trial subscriptions) and a registry with public network access.

**Before you click**
- If the subscription already has a diagnostic setting named `aml-export` that points elsewhere, set `activityLogExportName` to another name (the template would overwrite it). Subscriptions are limited to 5 diagnostic settings.
- **At run time** the collector only needs Azure endpoints (Resource Manager, Resource Graph, Log Analytics and the DCR endpoint) and the registry. It does **not** need GitHub or PyPI. Public PIR collection additionally reads `azure.status.microsoft` (turn `enablePirs` off in a locked-down network). It uses no storage account, so policies that disable public access on storage do not affect it.
- **At deployment** the registry task builds the image from `sourceRepoUrl` at `sourceRef` (default: this repository, `main`). This is the only time the code is fetched from GitHub, and the build runs on Azure's task agents, not on your network. To control exactly what runs, fork the repository and/or pin `sourceRef` to a commit or tag. The deployment waits for the build and fails if it fails.
- **To run new code**, set a new `imageTag` (for example `v2`) and redeploy: an unchanged tag is not rebuilt.
- Public PIR collection uses an undocumented Microsoft endpoint. Turn `enablePirs` off if that is not acceptable for your organisation.
- More subscriptions: pass them in `additionalSubscriptionIds`. The template grants the collector Reader on them and creates the Activity Log export there too (see "Add a subscription"); you need Owner on each.
- **Wait 5-10 minutes after a deployment before the first manual run.** The job's role assignments (Log Analytics Reader, Monitoring Metrics Publisher) can take that long to propagate, and a run started earlier ends with exit code 1 within seconds. The hourly schedule recovers on its own.

Rebuild the button's template after changing the Bicep: `az bicep build --file infra\azuredeploy.bicep --outfile infra\azuredeploy.json`, then commit `infra/azuredeploy.json`. Code changes need no packaging step: they are built from the repository into the image at deployment.

## Architecture

![Azure Maintenance Ledger architecture](docs/images/architecture.svg)

Flow: Activity Log export and the hourly collector job -> Log Analytics -> KQL functions -> Workbook, alert and quarterly report. Details in [docs/architecture.md](docs/architecture.md). The diagram is generated by `python tools/build_diagram.py` from the official Azure icons in `docs/diagram/icons`.

## What it measures

| Term | Meaning |
|------|---------|
| Unplanned | Service Health `ServiceIssue`, plus Resource Health downtime not explained by a planned event |
| Planned | Service Health `PlannedMaintenance`, or a VM annotation with category Planned |
| Exposure | the event window (impact start to mitigation); **not** downtime |
| Downtime | minutes a resource was Unavailable per Resource Health (user-initiated excluded), added up across resources |

## Deploy from the command line (sandbox or customer tenant)

The button above is the simplest route. For development, or to deploy into an existing resource group, use the scripts. Prerequisites: PowerShell 7, Azure CLI with Bicep, Python 3.11+ (3.13 tested). Sign in with `az login` to an identity that can create resources and diagnostic settings.

```powershell
copy .env.example .env                      # set AML_SUBSCRIPTION_ID / AML_RESOURCE_GROUP / AML_LOCATION
az account show                              # confirm the subscription
.\scripts\deploy.ps1 -WhatIf                 # review
.\scripts\deploy.ps1                         # deploy (prints outputs: workspace id, DCR endpoint, ...)
# put workspace customer id, DCR endpoint and immutable id from the outputs into .env

.\scripts\enable-export.ps1 -WorkspaceResourceId <workspaceResourceId>   # Activity Log export, never overwrites existing settings
python tools\load_reference.py                                           # service catalog (edit reference/service_catalog.csv first)
.\scripts\backfill.ps1                                                   # PIRs, ARG, REST 365 d, Activity Log 89 d, inventory
python -m collector.backfill --only forecast                             # planning ranges
```

Your identity needs Monitoring Metrics Publisher on the DCR to ingest from your machine. For extra subscriptions see "Add a subscription". New code reaches the job when you deploy with a new `imageTag`.

The Workbook is deployed by `deploy.ps1` (Azure portal -> Monitor -> Workbooks -> "Azure Maintenance Ledger"). Viewers need Reader on the workbook and Log Analytics Reader on the workspace.

### Add a subscription

**Recommended: redeploy.** Add the subscription id to `additionalSubscriptionIds` and deploy the template again with the same resource group, prefix and `imageTag` (nothing is rebuilt). The template then:
- adds it to the job's `AML_SUBSCRIPTIONS`,
- grants the collector identity **Reader** on it (`grantReaderOnAdditionalSubscriptions`, default on), and
- creates the **Activity Log export** `aml-export` on it (`enableActivityLogExportOnAdditional`, default on).

The deploying identity needs Owner (or User Access Administrator) and permission to create diagnostic settings on each added subscription. If a subscription already has 5 diagnostic settings, or you lack those rights, turn the matching parameter off and use the scripts below. The history of the new subscription loads on the job's next runs.

**With scripts** (they read the identity and the subscription list from the deployed job; both ask before changing anything and skip what is already in place):

```powershell
.\scripts\grant-reader.ps1 -ResourceGroup <rg> -HostSubscriptionId <id> [-Apply]
.\scripts\enable-export.ps1 -WorkspaceResourceId <id> -ResourceGroup <rg> -HostSubscriptionId <id> [-WhatIf]
```

Without `-ResourceGroup` they use `-PrincipalId` and [config/subscriptions.json](config/subscriptions.json). If the job reports HTTP 403 `AuthorizationFailed` for a subscription, it is missing Reader there.

### Reports and checks

```powershell
python -m reporting.render_report --days 90            # reports\*.html and *.xlsx (self-contained, no CDN)
python tools\run_kql_checks.py [--synthetic]           # every function + workbook query against the workspace
python tools\seed_fixtures.py                          # synthetic rows (is_synthetic=true) for the checks
python tools\check_idempotency.py                      # two more collector runs add 0 rows to the deduplicated output
.\scripts\cost-report.ps1                              # billable GB and monthly estimate
pytest ; ruff check . ; python tools\build_workbook.py --check ; python tools\build_diagram.py --check
```

Runbook: [docs/runbook.md](docs/runbook.md). Cost: [docs/cost.md](docs/cost.md). Evidence and decisions: [docs/decisions.md](docs/decisions.md).

## Caveats

- History starts when collection starts (plus whatever REST/ARG/Activity Log still hold).
- Resource Health does not record transitions to Unknown or short blips, and is not a billing-grade availability measure.
- Resource Health intervals that stay open for more than 3 days are treated as stale (usually deleted resources) and excluded; see D-07 in the decisions file.
- Planned/unplanned classification of Resource Health intervals cannot use region (not present on those rows); VM annotations take precedence.
- Public PIRs come from an undocumented endpoint and cover broad-impact incidents only; they are labelled Azure-wide.
- The Workbook does not compare availability with an SLA or show an expected-downtime range. The daily forecast job still runs and fills `AzMaintenanceForecast_CL`, but nothing displays it.
- The collector runs in a Container Apps Job because policy in governed subscriptions often disables public access on storage accounts, which Azure Functions needs (see D-17 and D-21 in the decisions file). The same collectors run from your machine with `python -m collector.backfill`.

## Uninstall

1. Remove the Activity Log export: `az monitor diagnostic-settings subscription delete --name aml-export --subscription <id> --yes` (leave any other setting alone).
2. Delete the resource group (`az group delete -n <rg>`), which removes the workspace (and the ledger), DCR, Container Apps environment and job, and Workbook.
3. Remove the Reader role assignment created for the job identity (it disappears with the identity, but check the subscription scope).

## Layout

`AGENTS.md` (rules and validated facts) | `config/` | `docs/` | `infra/` (Bicep) | `kql/` (workspace functions, `arg/`, `workbook/`, `queries/`, `report/`) | `src/collector` (Functions, sources, backfill CLI) | `src/analytics` (intervals, classify, availability, forecast, SLA) | `src/reporting` | `tools/` | `workbook/` | `reference/` | `scripts/` | `tests/` | `poc/` (original proof of concept)
