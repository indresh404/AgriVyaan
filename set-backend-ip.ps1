# Updates BACKEND_URL in app/.env to the laptop's current LAN IPv4 address.
# Usage:
#   powershell -ExecutionPolicy Bypass -File .\set-backend-ip.ps1
#   powershell -ExecutionPolicy Bypass -File .\set-backend-ip.ps1 -Ip 192.168.1.26
param(
  [string]$Ip = "",
  [int]$Port = 8000
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$envFile = Join-Path $root "app\.env"

if (-not (Test-Path $envFile)) {
  Copy-Item (Join-Path $root "app\.env.example") $envFile
  Write-Host "Created app\.env from app\.env.example"
}

if (-not $Ip) {
  $candidates = Get-NetIPConfiguration |
    Where-Object { $_.IPv4Address -and $_.NetAdapter.Status -eq "Up" -and $_.IPv4DefaultGateway } |
    ForEach-Object {
      [pscustomobject]@{
        Name = $_.InterfaceAlias
        Ip = ($_.IPv4Address | Select-Object -First 1).IPAddress
      }
    }
  # Prefer Ethernet when the laptop is plugged in, otherwise use Wi-Fi.
  $chosen = $candidates | Where-Object { $_.Name -match "Ethernet" } | Select-Object -First 1
  if (-not $chosen) { $chosen = $candidates | Where-Object { $_.Name -match "Wi-?Fi" } | Select-Object -First 1 }
  if (-not $chosen) { $chosen = $candidates | Select-Object -First 1 }
  if (-not $chosen) {
    throw "Could not detect a LAN IPv4 address. Pass -Ip <address> manually."
  }
  $Ip = $chosen.Ip
  Write-Host "Detected $($chosen.Name): $Ip"
}

$url = "http://${Ip}:${Port}/v1"
$lines = Get-Content $envFile
$found = $false
$updated = foreach ($line in $lines) {
  if ($line -match "^\s*BACKEND_URL\s*=") {
    $found = $true
    "BACKEND_URL=$url"
  } else {
    $line
  }
}
if (-not $found) { $updated += "BACKEND_URL=$url" }
[System.IO.File]::WriteAllLines($envFile, $updated, (New-Object System.Text.UTF8Encoding($false)))
Write-Host "Updated app\.env -> BACKEND_URL=$url"
Write-Host "Make sure the backend is running with: uvicorn app.main:app --host 0.0.0.0 --port $Port"
