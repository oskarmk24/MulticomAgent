import pytest
from multicom_agent.tools.compatibility import (
    get_product_info,
    check_build_compatibility,
    find_products,
    search_products,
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

# Test A and B run through the build validation, the only compatibility check the agent uses.

def test_build_check_success_am5():
    # Test A: Ryzen 5 7600X + ASUS TUF B650
    result = check_build_compatibility(["MC-CPU-001", "MC-MB-001"])
    assert result["status"] == "COMPATIBLE"
    assert result["total_price"] == 2790 + 2390
    socket = next(c for c in result["checks"] if c["rule"].startswith("Sokkel"))
    assert socket["status"] == "PASS" and "AM5" in socket["message"]

def test_build_check_mismatch_lga1700_vs_am5():
    # Test B: Intel i7-14700K (LGA 1700) + ASUS TUF B650 (AM5)
    result = check_build_compatibility(["MC-CPU-007", "MC-MB-001"])
    assert result["status"] == "INCOMPATIBLE"
    socket = next(c for c in result["checks"] if c["rule"].startswith("Sokkel"))
    assert socket["status"] == "FAIL"
    assert "LGA 1700" in socket["message"] and "AM5" in socket["message"]

def test_build_check_handles_unknown_id():
    result = check_build_compatibility(["MC-UNKNOWN", "MC-MB-001"])
    assert result["status"] == "INCOMPATIBLE"
    assert result["not_found"] == ["MC-UNKNOWN"]

def test_two_cpus_are_never_reported_compatible():
    result = check_build_compatibility(["MC-CPU-001", "MC-CPU-002"])
    assert result["status"] != "COMPATIBLE"
    assert result["duplicate_categories"] == ["CPU"]


def test_find_products_without_budget_shows_cheapest_first():
    hits = find_products(category="Hovedkort", socket="am5")
    assert hits, "expected AM5 motherboards in seed data"
    assert all(h["kategori"] == "Hovedkort" for h in hits)
    assert all(h["spesifikasjoner"]["socket_type"] == "AM5" for h in hits)
    prices = [h["pris"] for h in hits]
    assert prices == sorted(prices)


def test_find_products_with_budget_shows_most_expensive_within_budget_first():
    hits = find_products(category="CPU", max_price=3000)
    prices = [h["pris"] for h in hits]
    assert prices and all(p <= 3000 for p in prices)
    assert prices == sorted(prices, reverse=True)
    assert find_products(query="finnes-ikke-produkt") == []


def test_find_products_min_price_and_unlimited():
    every_cpu = find_products(category="CPU", limit=None)
    assert len(every_cpu) == 10                           # all seed CPUs, not just the first 8
    middle = find_products(category="CPU", min_price=3000, max_price=5000, limit=None)
    assert middle and all(3000 <= h["pris"] <= 5000 for h in middle)
    assert len(middle) < len(every_cpu)


def test_specialist_search_report():
    from multicom_agent.agent.specialist import specialist_search
    report = specialist_search(category="CPU", max_price="3000", in_stock_only="false")
    assert report.startswith("SØKERESULTAT")
    assert "kr" in report
    assert "dyreste innenfor budsjettet først" in report
    # The model is told how many matched in total, not just how many are shown
    everything = specialist_search(category="CPU")
    assert "viser 8 av 10 treff (billigste først)" in everything
    assert len(everything.splitlines()) == 1 + 8
    # A query that hits no product name falls back to the other filters
    fallback = specialist_search(category="CPU", query="gaming")
    assert "Ingen produktnavn inneholdt 'gaming'" in fallback
    # Filters that exclude everything still report no hits
    assert "Ingen produkter" in specialist_search(category="CPU", max_price=1)


# ---------- Short words in a product name must be whole words ----------

def test_ryzen_7_candidates_are_only_ryzen_7():
    # Seen in the Gemma eval: '7' also matched inside '7600X', so a Ryzen 5 and a Ryzen 9 were offered
    result = check_build_compatibility(["Ryzen 7", "ASUS TUF GAMING B650-PLUS"])
    candidates = result["ambiguous"]["Ryzen 7"]
    assert len(candidates) == 2
    assert all("Ryzen 7 " in c for c in candidates)


def test_search_query_with_short_word_finds_whole_words_only():
    names = [h["navn"] for h in find_products(category="CPU", query="ryzen 7", limit=None)]
    assert sorted(names) == ["AMD Ryzen 7 5700X3D Prosessor", "AMD Ryzen 7 7800X3D Prosessor"]


def test_short_word_is_not_found_inside_a_longer_word():
    # 'ti' is inside 'ELITE', but no product name has the word 'Ti'
    assert find_products(query="ti", limit=None) == []


def test_longer_words_may_still_be_part_of_a_model_code():
    # '14700' is part of '14700K', and 'x3d' is part of '7800X3D' and '5700X3D'
    assert {h["id"] for h in find_products(query="14700", limit=None)} == {"MC-CPU-007"}
    assert {h["id"] for h in find_products(query="x3d", limit=None)} == {"MC-CPU-002", "MC-CPU-005"}
