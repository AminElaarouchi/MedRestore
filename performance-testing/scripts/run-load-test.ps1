[CmdletBinding()]
param(
    [ValidateSet(10, 50, 100)]
    [int]$Users = 10,
    [int]$RampUpSec = 20,
    [int]$DurationSec = 60,
    [string]$Username = $env:MEDRESTORE_TEST_USER,
    [string]$Password = $env:MEDRESTORE_TEST_PASSWORD,
    [string]$AccessToken = $env:MEDRESTORE_ACCESS_TOKEN
)

. (Join-Path $PSScriptRoot 'common.ps1')

Invoke-MedRestoreJMeter `
    -TestName "load-test-${Users}u" `
    -PlanRelativePath 'plans\medrestore-load-test.jmx' `
    -Username $Username `
    -Password $Password `
    -AccessToken $AccessToken `
    -ExtraProperties @{
        LOAD_THREADS      = $Users
        LOAD_RAMP_UP_SEC  = $RampUpSec
        LOAD_DURATION_SEC = $DurationSec
    }
