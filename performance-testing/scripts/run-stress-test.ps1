[CmdletBinding()]
param(
    [int]$Stage1Threads = 15,
    [int]$Stage2Threads = 35,
    [int]$Stage3Threads = 60,
    [int]$StageRampSec = 15,
    [int]$StageHoldSec = 30,
    [double]$MaxErrorPct = 15.0,
    [int]$MaxAvgRtMs = 5000,
    [string]$Username = $env:MEDRESTORE_TEST_USER,
    [string]$Password = $env:MEDRESTORE_TEST_PASSWORD,
    [string]$AccessToken = $env:MEDRESTORE_ACCESS_TOKEN
)

. (Join-Path $PSScriptRoot 'common.ps1')

Invoke-MedRestoreJMeter `
    -TestName 'stress-test' `
    -PlanRelativePath 'plans\medrestore-stress-test.jmx' `
    -Username $Username `
    -Password $Password `
    -AccessToken $AccessToken `
    -ExtraProperties @{
        STRESS_STAGE1_THREADS = $Stage1Threads
        STRESS_STAGE2_THREADS = $Stage2Threads
        STRESS_STAGE3_THREADS = $Stage3Threads
        STRESS_STAGE_RAMP_SEC = $StageRampSec
        STRESS_STAGE_HOLD_SEC = $StageHoldSec
        STRESS_MAX_ERROR_PCT  = $MaxErrorPct
        STRESS_MAX_AVG_RT_MS  = $MaxAvgRtMs
    }
