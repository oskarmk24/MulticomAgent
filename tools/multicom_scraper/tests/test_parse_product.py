"""Unit tests for the parser. None of these touch the network.

Run:  pytest
"""
import json
import os

import pytest

from scraper import parse_product_html

# ---------- Tests on hand-written HTML: check our code's logic ----------

FAKE_PAGE = """
<html><head>
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Product",
  "name": "Gigabyte Test Board",
  "sku": "12345",
  "brand": {"@type": "Brand", "name": "Gigabyte"},
  "offers": {
    "@type": "Offer",
    "price": "1990.00",
    "priceCurrency": "NOK",
    "availability": "https://schema.org/InStock"
  }
}
</script>
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "BreadcrumbList",
  "itemListElement": [
    {"@type": "ListItem", "position": 1, "name": "PC-komponenter"},
    {"@type": "ListItem", "position": 2, "item": {"@id": "/x", "name": "Hovedkort"}}
  ]
}
</script>
</head><body></body></html>
"""


def test_reads_product_fields():
    p = parse_product_html(FAKE_PAGE, "https://example/p1")
    assert p["url"] == "https://example/p1"
    assert p["name"] == "Gigabyte Test Board"
    assert p["price"] == "1990.00"
    assert p["currency"] == "NOK"
    assert p["availability"] == "InStock"
    assert p["brand"] == "Gigabyte"
    assert p["sku"] == "12345"


def test_reads_breadcrumb_category():
    p = parse_product_html(FAKE_PAGE)
    assert p["category"] == "PC-komponenter > Hovedkort"


def test_offers_as_list_and_brand_as_string():
    html = """<script type="application/ld+json">
    {"@type": "Product", "name": "X", "brand": "Asus",
     "offers": [{"price": 500, "priceCurrency": "NOK"}]}
    </script>"""
    p = parse_product_html(html)
    assert p["brand"] == "Asus"
    assert p["price"] == "500"
    assert p["category"] == ""        # no breadcrumbs -> empty, not a crash


def test_handles_graph_wrapper():
    html = """<script type="application/ld+json">
    {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "name": "ignore me"},
        {"@type": "Product", "name": "Inside graph", "offers": {"price": "1"}}
    ]}</script>"""
    assert parse_product_html(html)["name"] == "Inside graph"


def test_skips_broken_json_block():
    html = """<script type="application/ld+json">{ not valid json </script>
    <script type="application/ld+json">{"@type": "Product", "name": "OK"}</script>"""
    assert parse_product_html(html)["name"] == "OK"


SPEC_TABLE = """
<table class="table table-hover table-specification">
  <tr class="group-header"><th colspan="2"><h3>Prosessor</h3></th></tr>
  <tr><td>Prosessorstøpsel</td><td>LGA 1851 (Socket V1)</td></tr>
  <tr class="group-header"><th colspan="2"><h3>Minne</h3></th></tr>
  <tr><td>Støttede minnetyper</td><td>DDR5-SDRAM</td></tr>
  <tr><td>Antall minnespor</td><td>4</td></tr>
</table>
"""


def test_reads_spec_table_grouped():
    specs = json.loads(parse_product_html(FAKE_PAGE + SPEC_TABLE)["specs"])
    assert specs == {
        "Prosessor": {"Prosessorstøpsel": "LGA 1851 (Socket V1)"},
        "Minne": {"Støttede minnetyper": "DDR5-SDRAM", "Antall minnespor": "4"},
    }


def test_no_spec_table_gives_empty_specs():
    assert json.loads(parse_product_html(FAKE_PAGE)["specs"]) == {}


def test_raises_when_no_product():
    with pytest.raises(ValueError):
        parse_product_html("<html><body>No JSON-LD here</body></html>")


# ---------- Test on the real saved Multicom page ----------
# Skipped until you have run save_fixture.py once.

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "gigabyte.html")


@pytest.mark.skipif(not os.path.exists(FIXTURE), reason="run save_fixture.py first")
def test_real_gigabyte_page():
    with open(FIXTURE, encoding="utf-8") as f:
        p = parse_product_html(f.read(), "gigabyte")
    print(p)                          # shown with: pytest -s
    assert "gigabyte" in p["name"].lower()
    assert float(p["price"]) > 0
    assert p["currency"] == "NOK"
    # The compatibility fields the AI needs for a motherboard
    specs = json.loads(p["specs"])
    assert specs["Prosessor"]["Prosessorstøpsel"] == "LGA 1851 (Socket V1)"
    assert specs["Minne"]["Støttede minnetyper"] == "DDR5-SDRAM"
    # Form factor sits in a group we don't hard-code, so search all groups
    form_factors = [rows["Hovedkort formfaktor"] for rows in specs.values() if "Hovedkort formfaktor" in rows]
    assert form_factors == ["ATX"]
