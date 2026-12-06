// Container registry for the collector image, built once at deployment time from the public source repository with an ACR task.
// After that the scheduled job pulls the image from this registry: it needs no access to GitHub or PyPI at run time.
// The job pulls with a user-assigned identity that has only AcrPull (no admin user, no keys).
param location string
param prefix string
param tags object = {}
@description('Git repository the ACR task builds from. Fork it to control the code.')
param sourceRepoUrl string
@description('Branch, tag or commit to build. Pin a commit or tag to control exactly which code is built.')
param sourceRef string
@description('Image tag. Change it to build and deploy new code: an unchanged tag is not rebuilt.')
param imageTag string

var imageName = 'aml-collector'
var acrPullRole = '7f951dda-4ed3-4680-a7ca-43fe172d538d'

resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: '${prefix}${uniqueString(resourceGroup().id)}'
  location: location
  tags: tags
  sku: { name: 'Basic' }
  properties: {
    adminUserEnabled: false
  }
}

resource pullIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: '${prefix}-pull'
  location: location
  tags: tags
}

resource pullRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(acr.id, pullIdentity.id, acrPullRole)
  scope: acr
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', acrPullRole)
    principalId: pullIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

// One-time build: the deployment waits until the image has been built and pushed.
resource build 'Microsoft.ContainerRegistry/registries/taskRuns@2019-06-01-preview' = {
  parent: acr
  name: 'build${uniqueString(sourceRepoUrl, sourceRef, imageTag)}'
  properties: {
    runRequest: {
      type: 'DockerBuildRequest'
      sourceLocation: '${sourceRepoUrl}#${sourceRef}'
      dockerFilePath: 'Dockerfile'
      imageNames: ['${imageName}:${imageTag}']
      isPushEnabled: true
      noCache: false
      platform: { os: 'Linux', architecture: 'amd64' }
    }
  }
}

output registryServer string = acr.properties.loginServer
output image string = '${acr.properties.loginServer}/${imageName}:${imageTag}'
output pullIdentityId string = pullIdentity.id
output registryName string = acr.name
