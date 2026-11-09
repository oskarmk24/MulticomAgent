"""Offline tests for the sitemap-based collector (no network)."""
from multicom_agent.scraper.parser import extract_chipset_from_text, socket_from_chipset
from multicom_agent.scraper.sitemap import (
    classify_product_url,
    extract_jsonld_product,
    product_from_jsonld,
    product_number,
)

CPU_PAGE = """<html><head><script type="application/ld+json">
{"@context":"http://schema.org/","@type":"Product",
 "name":"AMD - Ryzen 7 9700X - AM5 8 kjerner/16 tråder",
 "description":"AMD Ryzen 7 9700X - Socket AM5 - CPU-kjerner: 8",
 "sku":"1004925112","mpn":"100-100001404WOF",
 "offers":{"@type":"Offer","price":"3342.00","priceCurrency":"NOK",
   "url":"https://www.multicom.no/amd-ryzen-7-9700x-am5/cat-p/c/p1004925112",
   "availability":"http://schema.org/InStock"}}
</script></head></html>"""

BOARD_ITEM = {
    "@type": "Product",
    "name": "ASRock - B860M-X Gen5 Wifi Intel B860",
    "description": "ASRock B860M-X Gen5 Wifi Intel B860 (90-MXBSF-A0UAYZ)",
    "sku": "1007014005",
    "offers": {"price": "2508.00", "availability": "http://schema.org/OutOfStock"},
}


def test_chipset_lookup():
    assert extract_chipset_from_text("ASUS TUF GAMING B650-PLUS WIFI") == "B650"
    assert extract_chipset_from_text("asrock-x670e-pro-rs") == "X670E"
    assert extract_chipset_from_text("MSI PRO Z790-P") == "Z790"
    assert extract_chipset_from_text("Ryzen 7 9700X") is None
    assert socket_from_chipset("B860") == "LGA 1851"
    assert socket_from_chipset("Z790") == "LGA 1700"
    assert socket_from_chipset("X870E") == "AM5"
    assert socket_from_chipset("B550") == "AM4"
    assert socket_from_chipset(None) is None


def test_classify_product_url():
    base = "https://www.multicom.no"
    assert classify_product_url(f"{base}/amd-ryzen-7-9700x-am5/cat-p/c/p1004925112") == "CPU"
    assert classify_product_url(f"{base}/intel-core-i7-14700k/cat-p/c/p1") == "CPU"
    assert classify_product_url(f"{base}/asrock-b860m-x-gen5-wifi-intel/cat-p/c/p1007014005") == "Hovedkort"
    # Spare parts, complete PCs and other products are rejected
    assert classify_product_url(f"{base}/acer-main-bdb650rtkdtxv10/cat-p/c/p1004893761") is None
    assert classify_product_url(f"{base}/asrock-deskslim-b760-nettop-black/cat-p/c/p1006906062") is None
    assert classify_product_url(f"{base}/apple-macbook-pro-14-space/cat-p/c/p1007100496") is None


def test_product_number_orders_newest_first():
    assert product_number("https://www.multicom.no/x/cat-p/c/p1007014005") == 1007014005
    assert product_number("https://www.multicom.no/x/cat-c/c100098") == 0


def test_cpu_from_jsonld():
    item = extract_jsonld_product(CPU_PAGE)
    product = product_from_jsonld(item, "CPU", "unused")
    assert product is not None
    assert product.id == "MC-1004925112"
    assert product.pris == 3342
    assert product.socket_type == "AM5"
    assert product.spesifikasjoner["lagerstatus"] == "På lager"


def test_motherboard_socket_from_chipset():
    product = product_from_jsonld(BOARD_ITEM, "Hovedkort", "https://www.multicom.no/x/cat-p/c/p1007014005")
    assert product is not None
    assert product.socket_type == "LGA 1851"
    assert product.spesifikasjoner["brikkesett"] == "B860"
    assert product.spesifikasjoner["lagerstatus"] == "Ikke på lager"


def test_product_without_socket_is_skipped():
    item = {**BOARD_ITEM, "name": "ASRock tilbehør", "description": "ingen info"}
    assert product_from_jsonld(item, "Hovedkort", "x") is None
    assert extract_jsonld_product("<html>no data</html>") is None
