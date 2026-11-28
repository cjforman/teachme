<#
.SYNOPSIS
  Run the teachme CLI from any directory (PowerShell).
.EXAMPLE
  <teachme>\scripts\teachme.ps1 status <project repo>\teacher\<paper>\<module>
  <teachme>\scripts\teachme.ps1 grade <unit_dir> <attempt_id> --result pass --feedback "..."
.NOTES
  Which python is used: see scripts\_python.ps1 (TEACHME_PYTHON, then a conda
  env named by TEACHME_CONDA_ENV, then python on PATH). PATH and PYTHONPATH
  are set for this process only.
#>
$ErrorActionPreference = "Stop"

$Repo = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot "_python.ps1")

$env:PYTHONPATH = if ($env:PYTHONPATH) { "$Repo$([IO.Path]::PathSeparator)$env:PYTHONPATH" } else { $Repo }
$env:PYTHONIOENCODING = "utf-8"

& $Python -m teachme @args
exit $LASTEXITCODE
