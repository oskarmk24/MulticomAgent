#!/usr/bin/env bash
# Builds the GitHub Pages demo into _site/: the demo pages from widget/demo/ with the widget, the
# backend's Python (run in the browser, see widget/demo/nettleser-backend.js) and the made-up demo
# products. Never the scraped data_test.json (Multicom's agreement: no sharing): widget/vite.config.ts
# reads widget/demo/demokatalog.json in this build whatever else lies on the machine.
#
#   bash pages/bygg.sh                    # from the repository root
#   python3 -m http.server -d _site 8000  # then open http://localhost:8000
#
# The GitHub Actions workflow .github/workflows/pages.yml runs the same script.

set -euo pipefail
cd "$(dirname "$0")/../widget"

npm ci --silent --no-audit --no-fund
npm run build:pages --silent

# A safety net for the agreement with Multicom: the build must hold the made-up products only.
if grep -q '"kilde":"data_test.json"' ../_site/demo/katalog.json; then
  echo "Feil: _site inneholder data_test.json. Den skal aldri publiseres." >&2
  exit 1
fi
echo "Bygget demoen i _site/"
