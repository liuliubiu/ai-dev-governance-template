$ErrorActionPreference = 'Stop'
python -m tools.dev.doctor --enable-hooks
if ($LASTEXITCODE -ne 0) { throw 'Unable to enable governance hooks safely.' }
