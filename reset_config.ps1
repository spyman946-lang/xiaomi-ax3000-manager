# Сброс config.json без Python (для переносной сборки)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

$json = @'
{
  "host": "http://192.168.100.1",
  "password": "",
  "encryption": "auto",
  "key": null,
  "device_id": null,
  "auto_refresh_sec": 15,
  "favorites": []
}
'@

$paths = @(
    (Join-Path $root "config.json")
)

$portableDir = Join-Path $root "dist\XiaomiAX3000"
if (Test-Path $portableDir) {
    $paths += (Join-Path $portableDir "config.json")
}

foreach ($p in $paths) {
    $dir = Split-Path -Parent $p
    if (-not (Test-Path $dir)) { continue }
    [System.IO.File]::WriteAllText($p, $json.TrimEnd() + "`n", [System.Text.UTF8Encoding]::new($false))
    Write-Host "OK: $p"
}
