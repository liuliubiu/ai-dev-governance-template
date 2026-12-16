$ErrorActionPreference = 'Stop'
git config core.hooksPath .githooks
if ($LASTEXITCODE -ne 0) { throw 'Unable to configure Git hooks path.' }
Write-Host 'Git hooks enabled. Verify with: git config --get core.hooksPath'
