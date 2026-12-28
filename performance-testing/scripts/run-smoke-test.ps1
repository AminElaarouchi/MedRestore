[CmdletBinding()]
param(
    [string]$Username = $env:MEDRESTORE_TEST_USER,
    [string]$Password = $env:MEDRESTORE_TEST_PASSWORD,
    [string]$AccessToken = $env:MEDRESTORE_ACCESS_TOKEN
)

. (Join-Path $PSScriptRoot 'common.ps1')

Invoke-MedRestoreJMeter `
    -TestName 'smoke-test' `
    -PlanRelativePath 'plans\medrestore-smoke-test.jmx' `
    -Username $Username `
    -Password $Password `
    -AccessToken $AccessToken
