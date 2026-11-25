#!/bin/sh
# Starter backend og testsidene i containeren. Brukes av Dockerfile.
set -e

# Med en Anthropic-nøkkel og uten valgt leverandør: bruk Claude, så trengs ikke Ollama.
if [ -z "$LLM_PROVIDER" ] && [ -n "$ANTHROPIC_API_KEY" ]; then
  export LLM_PROVIDER=anthropic
fi

if [ -f /app/data_test.json ]; then
  echo "Produktdata: data_test.json (ekte data fra multicom.no)"
else
  echo "Produktdata: oppdiktede demoprodukter (data_test.json var ikke med da bildet ble bygget)"
fi
echo "Språkmodell: ${LLM_PROVIDER:-ollama}"
echo "Åpne http://localhost:5173/?api=http://localhost:8787"

python -m uvicorn kjopsveileder.api:app --app-dir /app/backend --host 0.0.0.0 --port 8787 &
cd /app/widget
exec npm run dev -- --host 0.0.0.0
