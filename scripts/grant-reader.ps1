#Requires -Version 7
<#
.SYNOPSIS  Prints (default) or applies (-Apply, after confirmation) the Reader role assignments the collector identity needs.
.DESCRIPTION
  The collector job's system-assigned identity needs Reader on every subscription it reads (Azure Resource Graph + Service Health REST).
  Where the list comes from:
    -ResourceGroup <rg> [-HostSubscriptionId <id>] [-JobName aml-collect]   the deployed job: its identity and its AML_SUBSCRIPTIONS setting (recommended)
    otherwise                                                                -PrincipalId plus config/subscriptions.json
  Subscriptions where the identity already has Reader are skipped. Assignments are created with infra/modules/reader-sub.bicep so their
  names match the ones the one-click template creates (a hand-made assignment would make a later redeploy fail with RoleAssignmentExists).
  Nothing is granted without -Apply and an explicit 'yes'. You need Owner or User Access Administrator on each subscription.
#>
[CmdletBinding()]
param(
  [string]$PrincipalId,
  [string]$ResourceGroup,
  [string]$HostSubscriptionId,
  [string]$JobName = 'aml-collect',
  [switch]$Apply,
  [string]$Config = (Join-Path $PSScriptRoot '..\config\subscriptions.json')
)
$ErrorActionPreference = 'Stop'
$template = Join-Path $PSScriptRoot '..\infra\modules\reader-sub.bicep'

if ($ResourceGroup) {
  $sub = @(); if ($HostSubscriptionId) { $sub = @('--subscription', $HostSubscriptionId) }
  $job = az containerapp job show -n $JobName -g $ResourceGroup @sub -o json | ConvertFrom-Json
  if (-not $job) { throw "job $JobName not found in $ResourceGroup" }
  $PrincipalId = $job.identity.principalId
  $csv = ($job.properties.template.containers[0].env | Where-Object name -eq 'AML_SUBSCRIPTIONS').value
  $subs = @($csv -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ } | ForEach-Object { [pscustomobject]@{ id = $_; name = '' } })
} else {
  if (-not $PrincipalId) { throw 'Pass -PrincipalId, or -ResourceGroup to read the identity and subscriptions from the deployed job.' }
  $subs = (Get-Content $Config -Raw | ConvertFrom-Json).subscriptions
}

Write-Host 'Role assignments required:'
$todo = @()
foreach ($s in $subs) {
  $have = az role assignment list --subscription $s.id --assignee $PrincipalId --scope "/subscriptions/$($s.id)" --role Reader --query '[0].id' -o tsv 2>$null
  if ($have) { Write-Host "  Reader  already present on  /subscriptions/$($s.id)  $($s.name)"; continue }
  Write-Host "  Reader  ->  principal $PrincipalId  on  /subscriptions/$($s.id)  $($s.name)"
  $todo += $s
}
if (-not $todo) { Write-Host 'Nothing to do.'; return }
if (-not $Apply) { Write-Host "`nRun again with -Apply to create them."; return }
if ((Read-Host 'Create these role assignments? (yes/no)') -ne 'yes') { Write-Host 'Cancelled.'; return }
foreach ($s in $todo) {
  az deployment sub create --subscription $s.id --location centralindia --name aml-reader --template-file $template --parameters "principalId=$PrincipalId" -o none
  if ($LASTEXITCODE) { Write-Warning "failed for $($s.id)" } else { Write-Host "granted on $($s.id)" }
}
