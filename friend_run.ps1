# Runs the knowledge-graph extraction and the full evaluation on a PC with an NVIDIA GPU.
# Safe to rerun after an interruption: both jobs skip what is already done.
$ErrorActionPreference = "Continue"   # native tools write progress to stderr; failures are caught by exit code
Set-Location $PSScriptRoot
function Invoke-Compose { docker compose -f docker-compose.friend.yml @args; if ($LASTEXITCODE) { throw "docker compose $args failed" } }

if (-not (Test-Path .env)) { throw "Create a separate .env from .env.example and set a unique NEO4J_PASSWORD before running this batch" }
# 2. Start Ollama (GPU) and Neo4j, download the models (~15 GB the first time)
Invoke-Compose up -d ollama neo4j
foreach ($m in "bge-m3", "qwen2.5:7b", "mistral:7b", "llama3.1:8b") { Invoke-Compose exec ollama ollama pull $m }
Write-Host "Waiting for Neo4j..."
for ($i=0; $i -lt 45; $i++) {
    docker compose -f docker-compose.friend.yml exec -T neo4j sh -c 'cypher-shell -u neo4j -p "${NEO4J_AUTH#*/}" "RETURN 1"' *> $null
    if ($LASTEXITCODE -eq 0) { break }
    Start-Sleep 3
}
if ($i -ge 45) { throw "Neo4j unavailable" }
Invoke-Compose exec ollama ollama ps   # PROCESSOR should say GPU once a model is loaded

Invoke-Compose build jobs
Invoke-Compose run --rm jobs python -m diaguide.graph load
Invoke-Compose run --rm jobs python -m diaguide.graph stats
Invoke-Compose run --rm jobs bash eval/run_all.sh
