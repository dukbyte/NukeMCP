[CmdletBinding()]
param(
    [string]$NukePath = 'C:\Program Files\Nuke15.1v3\Nuke15.1.exe',
    [string]$Python = 'python'
)

$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
$oldPath = $env:NUKE_PATH
$oldPort = $env:NUKEMCP_PORT
$oldToken = $env:NUKEMCP_TOKEN
$oldPermission = $env:NUKEMCP_PERMISSION
try {
    if (-not (Test-Path -LiteralPath $NukePath -PathType Leaf)) {
        throw "Nuke executable not found. Pass -NukePath with the full path to your Nuke executable."
    }
    $py = Join-Path $PSScriptRoot '.probe-venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $py)) {
        & $Python -m venv .probe-venv
        if ($LASTEXITCODE -ne 0) { throw 'Python venv setup failed. Use Python 3.10 or newer.' }
    }
    & $py -m pip install --disable-pip-version-check -q -e '.[server]'
    if ($LASTEXITCODE -ne 0) { throw 'Server installation failed. Check internet access and Python version.' }

    $env:NUKEMCP_TOKEN = & $py -c 'import secrets;print(secrets.token_hex(32))'
    if ($LASTEXITCODE -ne 0) { throw 'Could not generate test credentials.' }
    $env:NUKEMCP_PORT = [string](Get-Random -Minimum 49152 -Maximum 64000)
    $env:NUKEMCP_PERMISSION = 'read'
    $env:NUKE_PATH = (@((Join-Path $PSScriptRoot 'plugin'), $oldPath) | Where-Object { $_ }) -join ';'
    $nuke = Start-Process -FilePath $NukePath -PassThru
    Write-Host "Started Nuke process $($nuke.Id). Wait for Nuke to finish loading."
    Read-Host 'Leave the Nuke window open, then press Enter here' | Out-Null
    $report = & $py -I -m nukemcp.probe
    $exit = $LASTEXITCODE
    if (-not $report) { throw 'No diagnostic report was returned.' }
    $data = ($report -join [Environment]::NewLine) | ConvertFrom-Json
    $file = Join-Path $PSScriptRoot 'NukeMCP-report.json'
    $data | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $file -Encoding UTF8
    Get-Content -LiteralPath $file
    Write-Host "Send this file: $file"
    if ($exit -ne 0 -or -not $data.ready) { Write-Warning 'Connection incomplete. Please send the report anyway.' }
} finally {
    $env:NUKE_PATH = $oldPath
    $env:NUKEMCP_PORT = $oldPort
    $env:NUKEMCP_TOKEN = $oldToken
    $env:NUKEMCP_PERMISSION = $oldPermission
    Pop-Location
}
