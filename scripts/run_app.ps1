<#
.SYNOPSIS
  Launch the teachme Streamlit app on one unit (PowerShell).
.EXAMPLE
  .\scripts\run_app.ps1 -Unit <project repo>\teacher\<paper>\<module> -Port 8765
.NOTES
  Which python is used: see scripts\_python.ps1.
#>
param(
    [Parameter(Mandatory = $true)][string]$Unit,
    [int]$Port = 8765
)
$ErrorActionPreference = "Stop"

$UnitPath = (Resolve-Path -LiteralPath $Unit).Path
. (Join-Path $PSScriptRoot "_python.ps1")

Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
# Bound to localhost: the app is not reachable from the network.
& $Python -m streamlit run (Join-Path "teachme" "serve.py") --server.port $Port --server.address localhost --server.headless true --browser.gatherUsageStats false -- --unit $UnitPath
exit $LASTEXITCODE
