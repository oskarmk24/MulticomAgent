#!/usr/bin/env bash
# Builds the GitHub Pages demo into _site/: the demo shop, the widget, the backend's Python and
# the made-up demo products. Never the scraped data_test.json (Multicom's agreement: no sharing).
#
#   bash pages/bygg.sh                    # from the repository root
#   python3 -m http.server -d _site 8000  # then open http://localhost:8000
#
# The GitHub Actions workflow .github/workflows/pages.yml runs the same script.

set -euo pipefail
cd "$(dirname "$0")/.."

UT=_site
rm -rf "$UT"
mkdir -p "$UT/python/kjopsveileder"

(cd widget && npm ci --silent --no-audit --no-fund && npm run build --silent)
cp widget/dist/kjopsveileder.js "$UT/"

cp pages/index.html pages/butikk.js pages/butikk.css pages/nettleser-backend.js "$UT/"
cp pages/nettleser_backend.py "$UT/python/"
for modul in __init__ agent for_kassen katalog kompatibilitet kontrakt nevnt sprakmodell; do
  cp "backend/kjopsveileder/$modul.py" "$UT/python/kjopsveileder/"
done

# The demo products link to the local demo's product pages; here they point at the product list.
python3 - widget/demo/demokatalog.json "$UT/demokatalog.json" <<'PY'
import json, sys
produkter = json.load(open(sys.argv[1], encoding="utf-8"))
for p in produkter:
    p["url"] = f"#vare-{p['id']}"
json.dump(produkter, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
PY

touch "$UT/.nojekyll"
echo "Bygget demoen i $UT/"
