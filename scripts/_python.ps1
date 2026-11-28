# Dot-sourced by teachme.ps1 and run_app.ps1. Sets $Python.
#
# Python is chosen in this order:
#   1. $env:TEACHME_PYTHON, the full path of a python executable;
#   2. the conda env named by $env:TEACHME_CONDA_ENV (default "teacher") under
#      <user folder>\.conda\envs, if that env exists;
#   3. `python` on PATH.
# Anything set here is set for this process only.

$CondaEnv = if ($env:TEACHME_CONDA_ENV) { $env:TEACHME_CONDA_ENV } else { "teacher" }
$EnvDir = if ($env:USERPROFILE) { Join-Path $env:USERPROFILE ".conda\envs\$CondaEnv" } else { $null }

if ($env:TEACHME_PYTHON) {
    $Python = $env:TEACHME_PYTHON
} elseif ($EnvDir -and (Test-Path -LiteralPath (Join-Path $EnvDir "python.exe"))) {
    # A conda env on Windows needs its DLL directories on PATH, or python exits with no output.
    $env:PATH = @($EnvDir, "$EnvDir\Library\bin", "$EnvDir\Library\usr\bin", "$EnvDir\Scripts", $env:PATH) -join ";"
    $Python = Join-Path $EnvDir "python.exe"
} else {
    $Python = "python"
}
