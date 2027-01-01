$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    docker build --progress=plain --no-cache -f tests/Dockerfile .
    if ($LASTEXITCODE -ne 0) { throw 'Échec de la suite de tests' }
} finally { Pop-Location }
