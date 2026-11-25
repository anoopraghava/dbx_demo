<#
.SYNOPSIS
  Automated deployment script for the Data Engineer (dbx_demo) using the
  environment-specific Service Principal provisioned by dbx_iac.
#>

param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("dev1", "dev2", "uat1", "uat2", "prod")]
    [string]$Target,

    [Parameter(Mandatory = $true)]
    [string]$WorkspaceUrl,

    [Parameter(Mandatory = $true)]
    [string]$ClientId,

    [Parameter(Mandatory = $true)]
    [string]$ClientSecret,

    [Parameter(Mandatory = $true)]
    [string]$TenantId,

    [switch]$RunServerlessJob
)

$ErrorActionPreference = "Stop"

$env:DATABRICKS_HOST   = $WorkspaceUrl
$env:ARM_CLIENT_ID     = $ClientId
$env:ARM_CLIENT_SECRET = $ClientSecret
$env:ARM_TENANT_ID     = $TenantId

Write-Host "=== 1. Validating DAB for target '$Target' ($WorkspaceUrl) ===" -ForegroundColor Cyan
databricks bundle validate -t $Target

Write-Host "=== 2. Deploying DAB to '$Target' as Service Principal ($ClientId) ===" -ForegroundColor Cyan
databricks bundle deploy -t $Target

if ($RunServerlessJob) {
    Write-Host "=== 3. Triggering Serverless Job (product_serverless_job) in '$Target' ===" -ForegroundColor Green
    databricks bundle run product_serverless_job -t $Target
}
