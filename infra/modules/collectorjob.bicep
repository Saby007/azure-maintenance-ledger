// Scheduled collector as an Azure Container Apps Job (consumption). No storage account is used, so it also works in
// subscriptions where policy disables public access on storage. The job runs the collector image from the customer's own
// container registry (infra/modules/collectorimage.bicep) and needs no access to GitHub or PyPI. Authentication is the job's
// system-assigned managed identity; a separate user-assigned identity with AcrPull is used only to pull the image.
param location string
param prefix string
param workspaceId string
@description('Full image reference in the customer registry, for example myacr.azurecr.io/aml-collector:v1.')
param image string
param registryServer string
param pullIdentityId string
param tags object = {}
@description('Environment variables for the collector.')
param appSettings object = {}
@description('UTC cron schedule. Hourly: the job only does what is due (see src/collector/job.py).')
param cron string = '15 * * * *'

resource env 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: '${prefix}-env'
  location: location
  tags: tags
  properties: {
    appLogsConfiguration: { destination: 'azure-monitor' }
    zoneRedundant: false
  }
}

resource envLogs 'Microsoft.Insights/diagnosticSettings@2021-05-01-preview' = {
  name: 'to-workspace'
  scope: env
  properties: {
    workspaceId: workspaceId
    logs: [
      { category: 'ContainerAppConsoleLogs', enabled: true }
      { category: 'ContainerAppSystemLogs', enabled: true }
    ]
  }
}

resource job 'Microsoft.App/jobs@2024-03-01' = {
  name: '${prefix}-collect'
  location: location
  tags: tags
  identity: {
    type: 'SystemAssigned, UserAssigned'
    userAssignedIdentities: { '${pullIdentityId}': {} }
  }
  properties: {
    environmentId: env.id
    configuration: {
      triggerType: 'Schedule'
      replicaTimeout: 1800
      replicaRetryLimit: 0
      registries: [
        { server: registryServer, identity: pullIdentityId }
      ]
      scheduleTriggerConfig: {
        cronExpression: cron
        parallelism: 1
        replicaCompletionCount: 1
      }
    }
    template: {
      containers: [
        {
          name: 'collector'
          image: image
          resources: { cpu: json('0.5'), memory: '1Gi' }
          env: [for k in objectKeys(appSettings): {
            name: k
            value: appSettings[k]
          }]
        }
      ]
    }
  }
}

output jobName string = job.name
output principalId string = job.identity.principalId
