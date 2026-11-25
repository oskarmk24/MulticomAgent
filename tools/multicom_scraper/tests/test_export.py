"""Tests for export_produkter.py: CSV row -> the agent's product format. No network."""
import csv
import json

from export_produkter import agent_socket, export, to_product


def raw(category, name, specs, price="1990.00", sku="123", availability="InStock"):
    return {"url": f"https://www.multicom.no/x/cat-p/c/p{sku}", "name": name, "price": price,
            "currency": "NOK", "availability": availability, "brand": "", "sku": sku,
            "category": category, "specs": json.dumps(specs, ensure_ascii=False)}


def test_agent_socket_spelling():
    assert agent_socket("LGA1700") == "LGA 1700"
    assert agent_socket("AM5, LGA1851") == "AM5, LGA 1851"
    assert agent_socket("AM5") == "AM5"


def test_cpu_becomes_agent_product():
    p, reason = to_product(raw("Prosessor", "Intel Core i9-14900KF", {
        "Prosessor": {"Prosessorstøpsel": "LGA 1700", "Prosessor grunnkraft": "125 W"},
        "Minne": {"Minnetyper som støttes av prosessor": "DDR4-SDRAM, DDR5-SDRAM"},
    }, price="4449.00", sku="555"), "2026-11-16")
    assert reason is None
    assert p["id"] == "MC-555"
    assert p["kategori"] == "CPU"
    assert p["pris"] == 4449
    s = p["spesifikasjoner"]
    assert s["socket_type"] == "LGA 1700"
    assert s["minnetype"] == "DDR4, DDR5"
    assert s["cpu_power_w"] == 125
    assert s["lagerstatus"] == "På lager"
    assert s["mangler"] == []
    assert s["data_hentet"] == "2026-11-16"


def test_case_without_specs_lists_what_is_missing():
    p, _ = to_product(raw("Kabinett & strømforsyning", "NZXT H5 Elite - utvidet ATX (E-ATX)", {},
                          availability="OutOfStock"), "2026-11-16")
    assert p["kategori"] == "Kabinett"
    assert p["spesifikasjoner"]["mangler"] == ["case_max_gpu_mm", "case_max_cooler_mm"]
    assert p["spesifikasjoner"]["har_spesifikasjoner"] is False
    assert p["spesifikasjoner"]["lagerstatus"] == "Ikke på lager"


def test_psu_gets_watt_as_int():
    p, _ = to_product(raw("Strømforsyning", "MSI MAG A750GL 750W", {
        "Energihåndtering": {"Total strøm": "750 W"}}), "d")
    assert p["kategori"] == "PSU"
    assert p["spesifikasjoner"]["watt"] == 750


def test_complete_pc_and_untyped_rows_are_skipped():
    assert to_product(raw("Stasjonær PC", "Lenovo ThinkCentre", {}), "d")[0] is None
    assert to_product(raw("", "Old row without category", {}), "d")[0] is None


def test_row_without_price_is_skipped():
    p, reason = to_product(raw("Prosessor", "No price CPU", {}, price=""), "d")
    assert p is None and "price" in reason


def test_export_writes_json_and_drops_duplicates(tmp_path):
    src = tmp_path / "in.csv"
    rows = [raw("Prosessor", "CPU A", {"Prosessor": {"Prosessorstøpsel": "Sokkel AM5"}}, sku="1"),
            raw("Prosessor", "CPU A again", {}, sku="1"),
            raw("Stasjonær PC", "Some PC", {}, sku="2")]
    with open(src, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter=";")
        w.writeheader()
        w.writerows(rows)
    dst = tmp_path / "out.json"

    written, skipped = export(src, dst, scraped_on="2026-11-16")

    data = json.loads(dst.read_text(encoding="utf-8"))
    assert written == 1 and [p["navn"] for p in data] == ["CPU A"]
    assert data[0]["spesifikasjoner"]["socket_type"] == "AM5"
    assert sorted(reason for _, reason in skipped) == ["duplicate id", "no agent category for type 'pc'"]


def test_cooler_type_is_exported():
    water, _ = to_product(raw("Vannkjøling", "be quiet! Pure Loop 2 240mm", {
        "Vekt og dimensjoner": {"Høyde": "277 mm"}}), "d")
    air, _ = to_product(raw("Prosessorkjøling", "Noctua NH-U12S AM5", {
        "Vekt og dimensjoner": {"Høyde": "158 mm"}}), "d")
    assert water["spesifikasjoner"]["cooler_type"] == "vannkjøling"
    assert "cooler_height_mm" not in water["spesifikasjoner"]
    assert air["spesifikasjoner"]["cooler_type"] == "luftkjøling"
    assert air["spesifikasjoner"]["cooler_height_mm"] == 158
