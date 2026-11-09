import pytest
from multicom_agent.tools.compatibility import (
    get_product_info,
    check_compatibility,
    search_products,
    CompatibilityResult,
)

def test_get_product_info_by_id():
    prod = get_product_info("MC-CPU-001")
    assert prod is not None
    assert prod["id"] == "MC-CPU-001"
    assert "Ryzen 5 7600X" in prod["navn"]
    assert prod["spesifikasjoner"]["socket_type"] == "AM5"

def test_get_product_info_by_fuzzy_name():
    prod = get_product_info("Ryzen 5 7600X")
    assert prod is not None
    assert prod["id"] == "MC-CPU-001"

    mb = get_product_info("TUF GAMING B650-PLUS")
    assert mb is not None
    assert mb["id"] == "MC-MB-001"
    assert mb["spesifikasjoner"]["socket_type"] == "AM5"

def test_get_product_info_not_found():
    prod = get_product_info("NonexistentSuperGpu9000")
    assert prod is None

def test_search_products_returns_matching_list():
    results = search_products("AM5")
    assert len(results) >= 4
    for r in results:
        assert r["spesifikasjoner"]["socket_type"] == "AM5"

def test_check_compatibility_success_am5():
    # Test A: Ryzen 5 7600X + ASUS TUF B650
    result = check_compatibility("MC-CPU-001", "MC-MB-001")
    assert isinstance(result, dict)
    assert result["compatible"] is True
    assert result["socket_type"] == "AM5"
    assert result["cpu_name"] == "AMD Ryzen 5 7600X Prosessor"
    assert result["motherboard_name"] == "ASUS TUF GAMING B650-PLUS Hovedkort"
    assert result["total_price"] == 2790 + 2390
    assert "kompatible" in result["reason"].lower() or "matcher" in result["reason"].lower()

def test_check_compatibility_mismatch_lga1700_vs_am5():
    # Test B: Intel i7-14700K (LGA 1700) + ASUS TUF B650 (AM5)
    result = check_compatibility("MC-CPU-007", "MC-MB-001")
    assert result["compatible"] is False
    assert result["socket_type"] is None
    assert "passer ikke" in result["reason"].lower() or "støtter ikke" in result["reason"].lower() or "ulike" in result["reason"].lower()
    assert "lga 1700" in result["reason"].lower()
    assert "am5" in result["reason"].lower()

def test_check_compatibility_handles_unknown_id():
    result = check_compatibility("MC-UNKNOWN", "MC-MB-001")
    assert result["compatible"] is False
    assert "fant ikke" in result["reason"].lower() or "ugyldig" in result["reason"].lower()

def test_check_compatibility_validates_categories():
    # Attempting to check two CPUs together
    result = check_compatibility("MC-CPU-001", "MC-CPU-002")
    assert result["compatible"] is False
    assert "hovedkort" in result["reason"].lower()


def test_find_products_filters_and_sorts_by_price():
    from multicom_agent.tools.compatibility import find_products
    hits = find_products(category="Hovedkort", socket="am5")
    assert hits, "expected AM5 motherboards in seed data"
    assert all(h["kategori"] == "Hovedkort" for h in hits)
    assert all(h["spesifikasjoner"]["socket_type"] == "AM5" for h in hits)
    prices = [h["pris"] for h in hits]
    assert prices == sorted(prices)


def test_find_products_respects_budget_and_query():
    from multicom_agent.tools.compatibility import find_products
    cheap = find_products(category="CPU", max_price=3000)
    assert all(h["pris"] <= 3000 for h in cheap)
    assert find_products(query="finnes-ikke-produkt") == []


def test_specialist_search_report():
    from multicom_agent.agent.specialist import specialist_search
    report = specialist_search(category="CPU", max_price="3000", in_stock_only="false")
    assert report.startswith("SØKERESULTAT")
    assert "kr" in report
    # A query that hits no product name falls back to the other filters
    fallback = specialist_search(category="CPU", query="gaming")
    assert "Ingen produktnavn inneholdt 'gaming'" in fallback
    # Filters that exclude everything still report no hits
    assert "Ingen produkter" in specialist_search(category="CPU", max_price=1)
