# Fonctions communes pour l'exécution des tests Apache JMeter sur MedRestore

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Get-PerformanceRoot {
    return (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
}

function Invoke-DockerWithTimeout {
    param(
        [Parameter(Mandatory)][string[]]$Arguments,
        [int]$TimeoutSec = 10
    )
    $job = Start-Job -ScriptBlock {
        param($a)
        $out = & docker @a 2>&1
        [pscustomobject]@{ ExitCode = $LASTEXITCODE; Output = ($out -join "`n") }
    } -ArgumentList (,$Arguments)

    if (-not (Wait-Job $job -Timeout $TimeoutSec)) {
        Stop-Job $job -ErrorAction SilentlyContinue
        Remove-Job $job -Force -ErrorAction SilentlyContinue
        return [pscustomobject]@{ TimedOut = $true; ExitCode = -1; Output = '' }
    }
    $res = Receive-Job $job
    Remove-Job $job -Force -ErrorAction SilentlyContinue
    return [pscustomobject]@{ TimedOut = $false; ExitCode = $res.ExitCode; Output = $res.Output }
}

function Assert-DockerAvailable {
    Write-Host "[1/5] Vérification de Docker..." -ForegroundColor Cyan
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        throw "Docker CLI introuvable dans le PATH."
    }
    $res = Invoke-DockerWithTimeout -Arguments @('info', '--format', '{{.ServerVersion}}') -TimeoutSec 10
    if ($res.TimedOut) {
        Write-Warning "docker info a expiré (>10s) ; poursuite via vérifications HTTP directes."
        return $false
    }
    if ($res.ExitCode -ne 0) {
        throw "Le démon Docker Desktop n'est pas démarré ou est inaccessible."
    }
    Write-Host "  OK : Docker Desktop disponible (v$($res.Output.Trim()))." -ForegroundColor Green
    return $true
}

function Assert-MedRestoreHealthy {
    param(
        [string]$BaseUrl = 'http://localhost:4730',
        [bool]$DockerCliOk = $true
    )
    Write-Host "[2/5] Vérification de la santé des services MedRestore..." -ForegroundColor Cyan
    if ($DockerCliOk) {
        $requiredContainers = @(
            'medrestore-postgres-1',
            'medrestore-rabbitmq-1',
            'medrestore-inference-1',
            'medrestore-keycloak-1',
            'medrestore-image-service-1',
            'medrestore-restoration-service-1',
            'medrestore-comparison-service-1',
            'medrestore-api-gateway-1',
            'medrestore-frontend-1'
        )
        $psRes = Invoke-DockerWithTimeout -Arguments @('ps', '--filter', 'status=running', '--format', '{{.Names}}') -TimeoutSec 10
        if (-not $psRes.TimedOut -and $psRes.ExitCode -eq 0) {
            $running = @($psRes.Output -split "`r?`n" | Where-Object { $_ })
            $missing = @($requiredContainers | Where-Object { $running -notcontains $_ })
            if ($missing.Count -gt 0) {
                throw "Conteneurs MedRestore non démarrés : $($missing -join ', '). Lancez d'abord 'docker compose up -d'."
            }
            foreach ($hc in @('medrestore-postgres-1', 'medrestore-rabbitmq-1', 'medrestore-inference-1')) {
                $hcRes = Invoke-DockerWithTimeout -Arguments @('inspect', '--format', '{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}', $hc) -TimeoutSec 8
                if (-not $hcRes.TimedOut -and $hcRes.Output.Trim() -ne 'healthy') {
                    throw "Le conteneur $hc n'est pas healthy (état actuel : $($hcRes.Output.Trim()))."
                }
            }
        }
    }

    try {
        $fe = Invoke-WebRequest -Uri "$BaseUrl/" -UseBasicParsing -TimeoutSec 5
        if ($fe.StatusCode -ne 200) {
            throw "Frontend HTTP $($fe.StatusCode)"
        }
        $oidc = Invoke-WebRequest -Uri "$BaseUrl/auth/realms/medrestore/.well-known/openid-configuration" -UseBasicParsing -TimeoutSec 5
        if ($oidc.StatusCode -ne 200) {
            throw "Keycloak OIDC HTTP $($oidc.StatusCode)"
        }
    }
    catch {
        throw "Impossible de joindre MedRestore sur $BaseUrl : $_"
    }

    Write-Host "  OK : Frontend et Keycloak OIDC accessibles sur $BaseUrl." -ForegroundColor Green
}

function Assert-JavaAvailable {
    Write-Host "[3/6] Vérification de Java..." -ForegroundColor Cyan
    $javaCmd = Get-Command java -ErrorAction SilentlyContinue
    if (-not $javaCmd) {
        throw "Java introuvable dans le PATH. Apache JMeter 5.6.3 nécessite Java 8 à 21."
    }
    $verOut = (cmd.exe /c "java -version 2>&1")
$verOut = ($verOut | Select-Object -First 1).Trim()
    Write-Host "  OK : Java trouvé ($verOut)." -ForegroundColor Green
}

function Resolve-JMeterBinary {
    Write-Host "[4/6] Vérification d'Apache JMeter..." -ForegroundColor Cyan
    $cmd = Get-Command jmeter -ErrorAction SilentlyContinue
    if ($cmd) {
        Write-Host "  OK : JMeter trouvé via PATH ($($cmd.Source))." -ForegroundColor Green
        return $cmd.Source
    }
    if ($env:JMETER_HOME) {
        $candidate = Join-Path $env:JMETER_HOME 'bin\jmeter.bat'
        if (Test-Path $candidate) {
            Write-Host "  OK : JMeter trouvé via JMETER_HOME ($candidate)." -ForegroundColor Green
            return $candidate
        }
    }
    $localInstall = Get-ChildItem -Path 'D:\tools' -Filter 'jmeter.bat' -Recurse -Depth 3 -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($localInstall) {
        Write-Host "  OK : JMeter trouvé ($($localInstall.FullName))." -ForegroundColor Green
        return $localInstall.FullName
    }
    throw "Apache JMeter introuvable. Installez-le (voir performance-testing/README.md) ou définissez JMETER_HOME."
}

function Invoke-MedRestoreJMeter {
    param(
        [Parameter(Mandatory)][string]$TestName,
        [Parameter(Mandatory)][string]$PlanRelativePath,
        [string]$Username = $env:MEDRESTORE_TEST_USER,
        [string]$Password = $env:MEDRESTORE_TEST_PASSWORD,
        [string]$AccessToken = $env:MEDRESTORE_ACCESS_TOKEN,
        [hashtable]$ExtraProperties = @{}
    )

    $root = Get-PerformanceRoot
    $planPath = Join-Path $root $PlanRelativePath
    $configPath = Join-Path $root 'config\test-config.properties'

    if (-not (Test-Path $planPath)) {
        throw "Plan JMeter introuvable : $planPath"
    }
    if (-not (Test-Path $configPath)) {
        throw "Fichier de configuration introuvable : $configPath"
    }

    $dockerOk = Assert-DockerAvailable
    Assert-MedRestoreHealthy -DockerCliOk $dockerOk
    Assert-JavaAvailable
    $jmeterBin = Resolve-JMeterBinary

    # Vérifier qu'une méthode d'authentification est fournie (sans rien coder en dur)
    $csvPath = Join-Path $root 'data\users.csv'
    $csvHasPlaceholder = $false
    if (Test-Path $csvPath) {
        $csvContent = Get-Content $csvPath -Raw
        if ($csvContent -match '<SET_TEST_PASSWORD_OR_ENV_VAR>') {
            $csvHasPlaceholder = $true
        }
    }
    if ([string]::IsNullOrWhiteSpace($AccessToken) -and [string]::IsNullOrWhiteSpace($Password) -and $csvHasPlaceholder) {
        throw "Aucun mot de passe ou token fourni. Définissez `$env:MEDRESTORE_TEST_PASSWORD (ou -Password / -AccessToken), ou mettez à jour localement data\users.csv."
    }

    $timestamp = Get-Date -Format 'yyyyMMdd-HHmmss'
    $resultsDir = Join-Path $root 'results'
    $reportsDir = Join-Path $root 'reports'
    New-Item -ItemType Directory -Force -Path $resultsDir, $reportsDir | Out-Null

    $jtlPath = Join-Path $resultsDir "$TestName-$timestamp.jtl"
    $reportPath = Join-Path $reportsDir "$TestName-$timestamp"
    $logPath = Join-Path $resultsDir "$TestName-$timestamp.log"

    $args = @(
        '-n',
        '-t', $planPath,
        '-q', $configPath,
        '-l', $jtlPath,
        '-j', $logPath,
        '-e',
        '-o', $reportPath
    )

    if (-not [string]::IsNullOrWhiteSpace($Username)) {
        $args += "-JAUTH_USER=$Username"
    }
    if (-not [string]::IsNullOrWhiteSpace($Password)) {
        $args += "-JAUTH_PASSWORD=$Password"
    }
    if (-not [string]::IsNullOrWhiteSpace($AccessToken)) {
        $args += "-JACCESS_TOKEN=$AccessToken"
    }
    foreach ($key in $ExtraProperties.Keys) {
        $args += "-J$key=$($ExtraProperties[$key])"
    }

    Write-Host "[5/6] Exécution du test '$TestName' en mode non-GUI..." -ForegroundColor Cyan
    Push-Location $root
    try {
        & $jmeterBin @args
        $exitCode = $LASTEXITCODE
    }
    finally {
        Pop-Location
    }

    if ($exitCode -ne 0) {
        throw "JMeter a échoué avec le code $exitCode. Consultez : $logPath"
    }

    Write-Host "[6/6] Test terminé." -ForegroundColor Green
    Write-Host "  Résultats JTL  : $jtlPath"
    Write-Host "  Journal JMeter : $logPath"
    Write-Host "  Rapport HTML   : $(Join-Path $reportPath 'index.html')" -ForegroundColor Yellow

    return [pscustomobject]@{
        JtlPath    = $jtlPath
        LogPath    = $logPath
        ReportHtml = (Join-Path $reportPath 'index.html')
    }
}


