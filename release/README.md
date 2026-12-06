# Legacy collector package

`app.zip` is only here for **deployments made before D-25**, whose Container Apps Job still downloads this file from `main` at every run
(and runs `pip install` from PyPI). New deployments do not use it: they build the collector image once in the customer's own container
registry (`Dockerfile`, `infra/modules/collectorimage.bicep`).

The file is a frozen copy of the collector code. Do not update it. Redeploy an old deployment with the current template
(`infra/azuredeploy.json`) to move it to the registry-based job, and delete this folder once no old deployment remains.
