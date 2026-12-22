# Starts the whole DiaGuide app in Docker (see START.md). Safe to run again: done steps are skipped.
$ErrorActionPreference = "Continue"   # native tools write progress to stderr; failures are caught by exit code
Set-Location $PSScriptRoot
try { & "$PSScriptRoot\scripts\download-voices.ps1" } catch { throw }
$files = @("-f", "docker-compose.yml")
if (Get-Command nvidia-smi -ErrorAction SilentlyContinue) { $files += @("-f", "docker-compose.gpu.yml"); Write-Host "NVIDIA GPU found: Ollama will use it." }
else { Write-Host "No NVIDIA GPU found: Ollama runs on CPU (answers are slow)." }
function Invoke-Compose { docker compose @files @args; if ($LASTEXITCODE) { throw "docker compose $args failed" } }

# 1. Settings file and admin password (first time only)
if (-not (Test-Path .env)) {
    $password = [guid]::NewGuid().ToString("N")
    (Get-Content .env.example) -replace '^NEO4J_PASSWORD=.*', "NEO4J_PASSWORD=$password" | Set-Content .env -Encoding ascii
    try { Invoke-Compose build api } catch { Remove-Item .env; throw }   # no half-made .env: the password step must run again
    $pw = Read-Host "Choose a password for the admin page (10+ characters)" -AsSecureString
    $env:DIAGUIDE_PW = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($pw))
    $hash = (docker compose @files run --rm --no-deps -T -e DIAGUIDE_PW api python -c "import os; from diaguide.admin import hash_password as h; p = os.environ['DIAGUIDE_PW']; print(h(p) if len(p) >= 10 and len(p.encode()) <= 72 else 'short')" | Select-Object -Last 1)
    Remove-Item Env:DIAGUIDE_PW
    if ("$hash" -notmatch '^\$2') { Remove-Item .env; throw "Admin password not set (10+ characters needed). Run start.ps1 again." }
    (Get-Content .env) -replace '^ADMIN_PASSWORD_HASH=.*', "ADMIN_PASSWORD_HASH='$hash'" | Set-Content .env -Encoding utf8  # quotes: the hash contains $
}

# Never restore an old database over an existing one.
Invoke-Compose build api
Invoke-Compose up -d neo4j ollama
$ready = $false
for ($i=0; $i -lt 45; $i++) {
    docker compose @files exec -T neo4j sh -c 'export NEO4J_PASSWORD=${NEO4J_AUTH#*/}; echo RETURN 1 | cypher-shell -u neo4j' *> $null
    if ($LASTEXITCODE -eq 0) { $ready=$true; break }
    Start-Sleep 3
}
if (-not $ready) { throw "Neo4j did not become ready" }
Invoke-Compose run --rm --no-deps api python -m diaguide.graph load
# Do not require a network refresh when all required models are already present.
$installed = Invoke-Compose exec -T ollama ollama list
foreach ($m in "bge-m3:latest", "qwen2.5:7b") {
    if (-not ($installed -match ("^" + [regex]::Escape($m) + "\s"))) {
        Invoke-Compose exec -T ollama ollama pull $m
    }
}
Invoke-Compose run --rm --no-deps api python -c "from diaguide.voice import _whisper; _whisper()"
Invoke-Compose up -d --build --wait --wait-timeout 240
Write-Host "`nDiaGuide is running: http://localhost:8501  (Admin: http://localhost:8502, API: http://localhost:8000/docs, Neo4j: http://localhost:7474)"
Write-Host "Stop it with: docker compose down"
