param()
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
if (-not $env:NGROK_AUTHTOKEN) { throw 'Set NGROK_AUTHTOKEN in this PowerShell session first.' }
foreach ($port in @(4731)) {
    if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {
        throw "Port $port is already in use. No tunnel was started."
    }
}
$id = [guid]::NewGuid().ToString('N').Substring(0, 10)
$project = "medrestore-share-$id"
$dir = Join-Path $root "tmp\ngrok-$id"
New-Item -ItemType Directory -Path $dir -Force | Out-Null
$tunnel = "$project-ngrok"
$tunnelStarted = $false
$started = $false
Push-Location $root
try {
    & docker run -d --rm --name $tunnel -e NGROK_AUTHTOKEN ngrok/ngrok:latest http http://host.docker.internal:4731 --log=stdout --log-format=json | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Could not start the ngrok container.' }
    $tunnelStarted = $true
    $url = $null
    for ($i = 0; $i -lt 40; $i++) {
        try {
            $events = & docker logs $tunnel 2>&1 | ForEach-Object { try { $_.ToString() | ConvertFrom-Json -ErrorAction Stop } catch { } }
            $url = ($events | Where-Object { $_.url -like 'https://*' } | Select-Object -First 1).url
        } catch { }
        if ($url) { break }
        Start-Sleep -Seconds 1
    }
    if (-not $url) { throw 'No HTTPS ngrok endpoint was created. Check the ngrok account and container logs.' }
    $bytes = New-Object byte[] 24
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    $password = [Convert]::ToBase64String($bytes)
    $realm = Get-Content 'infrastructure/keycloak/medrestore-realm.json' -Raw | ConvertFrom-Json
    $client = $realm.clients | Where-Object clientId -eq 'medrestore-web'
    $client.redirectUris = @("$url/*")
    $client.webOrigins = @($url)
    $client.attributes.'post.logout.redirect.uris' = "$url/*"
    $realm.users[0].credentials[0].value = $password
    $realmPath = Join-Path $dir 'realm.json'
    $realm | ConvertTo-Json -Depth 50 | Set-Content -Encoding utf8 $realmPath
    $nginx = (Get-Content 'frontend/nginx.conf' -Raw).Replace('X-Forwarded-Proto $scheme','X-Forwarded-Proto https').Replace('X-Forwarded-Port 4730','X-Forwarded-Port 443')
    $nginxPath = Join-Path $dir 'nginx.conf'
    $nginx | Set-Content -Encoding ascii $nginxPath
    $realmMount = (ConvertTo-Json (($realmPath -replace '\\','/') + ':/opt/keycloak/data/import/medrestore-realm.json:ro') -Compress)
    $nginxMount = (ConvertTo-Json (($nginxPath -replace '\\','/') + ':/etc/nginx/conf.d/default.conf:ro') -Compress)
    $issuer = "$url/auth/realms/medrestore"
    $override = @"
services:
  frontend:
    ports: !override
      - '127.0.0.1:4731:80'
    volumes:
      - $nginxMount
  keycloak:
    environment:
      KC_HOSTNAME: '$url/auth'
    volumes:
      - $realmMount
  api-gateway:
    environment:
      SPRING_SECURITY_OAUTH2_RESOURCESERVER_JWT_ISSUER_URI: '$issuer'
  image-service:
    environment:
      SPRING_SECURITY_OAUTH2_RESOURCESERVER_JWT_ISSUER_URI: '$issuer'
  restoration-service:
    environment:
      SPRING_SECURITY_OAUTH2_RESOURCESERVER_JWT_ISSUER_URI: '$issuer'
  comparison-service:
    environment:
      SPRING_SECURITY_OAUTH2_RESOURCESERVER_JWT_ISSUER_URI: '$issuer'
"@
    $overridePath = Join-Path $dir 'compose.override.yaml'
    $override | Set-Content -Encoding utf8 $overridePath
    & docker compose -p $project -f compose.yaml -f $overridePath up --build -d
    if ($LASTEXITCODE -ne 0) { throw 'The isolated Compose stack failed to start.' }
    $started = $true
    @{
        url = $url
        username = 'demo'
        password = $password
        project = $project
        ngrokContainer = $tunnel
        override = $overridePath
    } | ConvertTo-Json | Set-Content -Encoding utf8 (Join-Path $dir 'connection.json')
    Write-Output "URL: $url"
    Write-Output "Username: demo"
    Write-Output "Password and stop details: $(Join-Path $dir 'connection.json')"
} finally {
    if (-not $started) {
        if ($tunnelStarted) { & docker stop $tunnel | Out-Null }
        if ($overridePath -and (Test-Path $overridePath)) {
            & docker compose -p $project -f compose.yaml -f $overridePath down
        }
    }
    Pop-Location
}
