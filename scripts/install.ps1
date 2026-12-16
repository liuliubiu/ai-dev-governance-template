$ErrorActionPreference = 'Stop'

# PowerShell 5.1 treats native-command stderr output as an error record.
# Relax it locally and decide success from the exit code instead.
# Keep this file ASCII-only: PS 5.1 reads BOM-less files as ANSI and can
# mis-parse non-ASCII text.
function Invoke-Native {
    param([string[]]$Command)
    $exe = $Command[0]
    $rest = @()
    if ($Command.Length -gt 1) { $rest = $Command[1..($Command.Length - 1)] }
    $ErrorActionPreference = 'Continue'
    & $exe @rest
    $code = $LASTEXITCODE
    if ($code -ne 0) {
        throw "Command failed (exit $code): $($Command -join ' ')"
    }
}

if (Get-Command py -ErrorAction SilentlyContinue) {
    Invoke-Native @('py', '-3', '-m', 'venv', '.venv')
} else {
    Invoke-Native @('python', '-m', 'venv', '.venv')
}

$VenvPython = Join-Path $PWD '.venv\Scripts\python.exe'
if (-not (Test-Path $VenvPython)) {
    throw "Virtual environment creation failed: $VenvPython"
}

Invoke-Native @($VenvPython, '-m', 'pip', 'install', '--upgrade', 'pip')
Invoke-Native @($VenvPython, '-m', 'pip', 'install', '-r', 'requirements.txt')
# Make packages under src/ importable (e.g. `import core`).
Invoke-Native @($VenvPython, '-m', 'pip', 'install', '-e', '.')
Invoke-Native @($VenvPython, '-m', 'tools.architecture.generate')
Invoke-Native @($VenvPython, '-m', 'tools.architecture.validate')
Invoke-Native @($VenvPython, '-m', 'unittest', 'discover', '-s', 'tests', '-v')

Write-Host "`nSetup complete. Initialize or inspect Git separately, then enable .githooks after the baseline commit."
