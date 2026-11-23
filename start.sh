#!/usr/bin/env bash
# Starter kjøpsveilederen på Mac (og Linux): backend på port 8787 og testsiden på port 5173.
# Første gang lager skriptet Python-miljøet og installerer alt som trengs.
#
#   ./start.sh
#
# Stopp med Ctrl+C. Windows: bruk start.ps1.

set -euo pipefail
cd "$(dirname "$0")"

gronn() { printf '\033[32m%s\033[0m\n' "$*"; }
gul() { printf '\033[33m%s\033[0m\n' "$*"; }
rod() { printf '\033[31m%s\033[0m\n' "$*"; }

# Leser én verdi fra .env (uten å kjøre filen).
fra_env() { [ -f .env ] && grep -E "^$1=" .env | tail -1 | cut -d= -f2- | tr -d '"' || true; }

# ---------- Programmer ----------
PYTHON=""
for kandidat in python3 python; do
  if command -v "$kandidat" >/dev/null 2>&1 && "$kandidat" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
    PYTHON="$kandidat"; break
  fi
done
[ -n "$PYTHON" ] || { rod "Fant ikke Python 3.10 eller nyere. Installer fra https://www.python.org/downloads/"; exit 1; }
command -v npm >/dev/null 2>&1 || { rod "Fant ikke Node.js. Installer fra https://nodejs.org/"; exit 1; }

# ---------- Python-miljø og pakker ----------
if [ ! -x .venv/bin/python ]; then
  gronn "Lager Python-miljø i .venv ..."
  "$PYTHON" -m venv .venv
fi
gronn "Sjekker Python-pakker ..."
.venv/bin/python -m pip install -q --disable-pip-version-check -r backend/requirements.txt

gronn "Sjekker Node-pakker ..."
(cd widget && npm install --silent --no-audit --no-fund)

# ---------- Innstillinger og data ----------
if [ ! -f .env ]; then
  cp .env.example .env
  gul "Laget .env fra .env.example. Endre den hvis du vil bruke Claude i stedet for Ollama."
fi
if [ -f data_test.json ]; then
  gronn "Produktdata: data_test.json (ekte data fra multicom.no)"
else
  gul "Fant ikke data_test.json. Bruker oppdiktede demoprodukter. Be gruppen om filen og legg den i prosjektmappen."
fi

# ---------- Ollama og modeller ----------
LEVERANDOR="$(fra_env LLM_PROVIDER)"; LEVERANDOR="${LEVERANDOR:-ollama}"
OLLAMA="$(fra_env OLLAMA_BASE_URL)"; OLLAMA="${OLLAMA:-http://localhost:11434}"
SPRAKMODELL="$(fra_env LLM_MODEL)"; SPRAKMODELL="${SPRAKMODELL:-gemma4:e4b}"
EMBEDDING="$(fra_env EMBEDDING_MODEL)"; EMBEDDING="${EMBEDDING:-bge-m3}"

if MODELLER="$(curl -fsS -m 3 "$OLLAMA/api/tags" 2>/dev/null)"; then
  trengs=("$EMBEDDING")
  [ "$LEVERANDOR" = "ollama" ] && trengs+=("$SPRAKMODELL")
  for modell in "${trengs[@]}"; do
    if ! grep -q "\"$modell" <<<"$MODELLER"; then
      gul "Ollama mangler modellen $modell. Last den ned med:  ollama pull $modell"
    fi
  done
else
  gul "Ollama svarer ikke på $OLLAMA. Start Ollama-appen. Uten den virker bare testsvarene og sjekken av handlevogna."
fi
if [ "$LEVERANDOR" = "anthropic" ] && [ -z "$(fra_env ANTHROPIC_API_KEY)" ]; then
  gul "LLM_PROVIDER=anthropic, men ANTHROPIC_API_KEY er tom i .env."
fi

# ---------- Start ----------
for port in 8787 5173; do
  if lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; then
    rod "Port $port er allerede i bruk. Kjører prosjektet allerede i et annet vindu?"; exit 1
  fi
done

gronn "Starter backend på http://localhost:8787 ..."
.venv/bin/python -m uvicorn kjopsveileder.api:app --app-dir backend --port 8787 &
BACKEND=$!
trap 'kill "$BACKEND" 2>/dev/null || true' EXIT INT TERM

ADRESSE="http://localhost:5173/?api=http://localhost:8787"
( sleep 4; command -v open >/dev/null 2>&1 && open "$ADRESSE" || true ) &
gronn "Starter testsiden. Åpne $ADRESSE   (stopp med Ctrl+C)"
cd widget && npm run dev
