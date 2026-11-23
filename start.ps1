# Starter kjøpsveilederen på Windows: backend på port 8787 og testsiden på port 5173.
# Første gang lager skriptet Python-miljøet og installerer alt som trengs.
#
#   powershell -ExecutionPolicy Bypass -File .\start.ps1
#
# Stopp med Ctrl+C. Mac: bruk start.sh.

# "Continue", not "Stop": Windows PowerShell 5.1 treats warnings a program writes to stderr as errors
# under "Stop". Exit codes are checked by hand instead.
$ErrorActionPreference = "Continue"
Set-Location -LiteralPath $PSScriptRoot

function Gronn($t) { Write-Host $t -ForegroundColor Green }
function Gul($t) { Write-Host $t -ForegroundColor Yellow }
function Rod($t) { Write-Host $t -ForegroundColor Red }

# Leser én verdi fra .env (uten å kjøre filen).
function FraEnv($navn, $standard) {
  if (Test-Path .env) {
    $linje = Get-Content .env | Where-Object { $_ -match "^$navn=" } | Select-Object -Last 1
    if ($linje) { $verdi = ($linje -split "=", 2)[1].Trim('"').Trim(); if ($verdi) { return $verdi } }
  }
  return $standard
}

# ---------- Programmer ----------
# "py" is the Python launcher from python.org. "python" alone may be the Microsoft Store stub,
# which only prints a message; the version check below catches that too.
$python = $null; $pyArgs = @()
if (Get-Command py -ErrorAction SilentlyContinue) { $python = "py"; $pyArgs = @("-3") }
elseif (Get-Command python -ErrorAction SilentlyContinue) { $python = "python" }
if ($python) {
  & $python @pyArgs -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)"
  if ($LASTEXITCODE -ne 0) { $python = $null }
}
if (-not $python) { Rod "Fant ikke Python 3.10 eller nyere. Installer fra https://www.python.org/downloads/ og huk av for 'Add python.exe to PATH'."; exit 1 }
if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) { Rod "Fant ikke Node.js. Installer fra https://nodejs.org/"; exit 1 }

# ---------- Python-miljø og pakker ----------
$venvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
  Gronn "Lager Python-miljø i .venv ..."
  & $python @pyArgs -m venv .venv
  if ($LASTEXITCODE -ne 0) { Rod "Klarte ikke å lage Python-miljøet."; exit 1 }
}
Gronn "Sjekker Python-pakker ..."
& $venvPython -m pip install -q --disable-pip-version-check -r backend\requirements.txt
if ($LASTEXITCODE -ne 0) { Rod "Installasjonen av Python-pakker feilet."; exit 1 }

Gronn "Sjekker Node-pakker ..."
Push-Location widget
& npm.cmd install --silent --no-audit --no-fund
$npmFeil = $LASTEXITCODE
Pop-Location
if ($npmFeil -ne 0) { Rod "npm install feilet."; exit 1 }

# ---------- Innstillinger og data ----------
if (-not (Test-Path .env)) {
  Copy-Item .env.example .env
  Gul "Laget .env fra .env.example. Endre den hvis du vil bruke Claude i stedet for Ollama."
}
if (Test-Path data_test.json) {
  Gronn "Produktdata: data_test.json (ekte data fra multicom.no)"
} else {
  Gul "Fant ikke data_test.json. Bruker oppdiktede demoprodukter. Be gruppen om filen og legg den i prosjektmappen."
}

# ---------- Ollama og modeller ----------
$leverandor = FraEnv "LLM_PROVIDER" "ollama"
$ollama = FraEnv "OLLAMA_BASE_URL" "http://localhost:11434"
$sprakmodell = FraEnv "LLM_MODEL" "gemma4:e4b"
$embedding = FraEnv "EMBEDDING_MODEL" "bge-m3"
try {
  $navn = (Invoke-RestMethod -Uri "$ollama/api/tags" -TimeoutSec 3).models.name
  $trengs = @($embedding); if ($leverandor -eq "ollama") { $trengs += $sprakmodell }
  foreach ($modell in $trengs) {
    if (-not ($navn | Where-Object { $_ -like "$modell*" })) { Gul "Ollama mangler modellen $modell. Last den ned med:  ollama pull $modell" }
  }
} catch {
  Gul "Ollama svarer ikke på $ollama. Start Ollama-appen. Uten den virker bare testsvarene og sjekken av handlevogna."
}
if ($leverandor -eq "anthropic" -and -not (FraEnv "ANTHROPIC_API_KEY" "")) { Gul "LLM_PROVIDER=anthropic, men ANTHROPIC_API_KEY er tom i .env." }

# ---------- Start ----------
foreach ($port in 8787, 5173) {
  if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {
    Rod "Port $port er allerede i bruk. Kjører prosjektet allerede i et annet vindu?"; exit 1
  }
}

Gronn "Starter backend på http://localhost:8787 ..."
$backend = Start-Process -FilePath $venvPython -NoNewWindow -PassThru `
  -ArgumentList "-m", "uvicorn", "kjopsveileder.api:app", "--app-dir", "backend", "--port", "8787"

$adresse = "http://localhost:5173/?api=http://localhost:8787"
Start-Job -ScriptBlock { param($u) Start-Sleep -Seconds 5; Start-Process $u } -ArgumentList $adresse | Out-Null
Gronn "Starter testsiden. Åpne $adresse   (stopp med Ctrl+C)"
Push-Location widget
try {
  & npm.cmd run dev
} finally {
  Pop-Location
  if ($backend -and -not $backend.HasExited) { Stop-Process -Id $backend.Id -Force -ErrorAction SilentlyContinue }
}
