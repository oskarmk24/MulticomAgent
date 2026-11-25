"""Tests for the compact AI file. The spec values are copied from the first real 10-product run."""
import json
import os

import pytest

from build_ai_file import extract_compat, normalise_memory, normalise_socket
from scraper import parse_product_html


def row(category, name, specs):
    return {"category": category, "name": name, "price": "1", "availability": "InStock",
            "url": "u", "specs": json.dumps(specs, ensure_ascii=False)}


# ---------- normalising ----------

@pytest.mark.parametrize("raw, expected", [
    ("Sokkel AM5", "AM5"),
    ("LGA 1851 (Socket V1)", "LGA1851"),
    ("LGA 1700", "LGA1700"),
    ("LGA1700, LGA 1851, AM4, AM5", "LGA1700, LGA1851, AM4, AM5"),
    ("", ""),
])
def test_normalise_socket(raw, expected):
    assert normalise_socket(raw) == expected


@pytest.mark.parametrize("raw, expected", [
    ("DDR5-SDRAM", "DDR5"),
    ("DDR4-SDRAM, DDR5-SDRAM", "DDR4, DDR5"),
    ("", ""),
])
def test_normalise_memory(raw, expected):
    assert normalise_memory(raw) == expected


# ---------- real products from the first run ----------

def test_motherboard_asus_proart():
    out = extract_compat(row("Hovedkort", "ASUS ProArt X870E", {
        "Prosessor": {"Prosessorstøpsel": "Sokkel AM5"},
        "Minne": {"Støttede minnetyper": "DDR5-SDRAM", "Antall minnespor": "4", "Maksimalt internminne": "192 GB"},
        "Egenskaper": {"Hovedkort formfaktor": "ATX"},
        "Utvidelsesspor": {"Antall M.2 (M)-spor": "4"},
    }))
    assert out["type"] == "motherboard"
    assert out["socket"] == "AM5"
    assert out["memory_type"] == "DDR5"
    assert (out["ram_slots"], out["max_ram_gb"]) == ("4", "192")
    assert out["form_factor"] == "ATX"
    assert out["m2_slots"] == "4"


def test_cpu_i9_14900kf():
    out = extract_compat(row("Prosessor", "Intel Core i9-14900KF", {
        "Prosessor": {"Prosessorstøpsel": "LGA 1700", "Prosessor grunnkraft": "125 W", "Maksimal turbokraft": "253 W"},
        "Minne": {"Minnetyper som støttes av prosessor": "DDR4-SDRAM, DDR5-SDRAM"},
    }))
    assert out["type"] == "cpu"
    assert out["socket"] == "LGA1700"
    assert out["memory_type"] == "DDR4, DDR5"
    assert (out["cpu_power_w"], out["cpu_max_power_w"]) == ("125", "253")


def test_ssd_samsung_990_pro():
    out = extract_compat(row("Intern SSD", "Samsung 990 PRO 2TB", {
        "Egenskaper": {"SSD-formfaktor": "M.2", "Videoopptaksgrensesnitt": "PCI Express 4.0",
                       "Minnetype": "V-NAND MLC", "M.2 SSD størrelse": "2280 (22 x 80 mm)"},
    }))
    assert out["type"] == "ssd"
    assert out["m2_size"] == "2280"
    assert out["interface"] == "PCI Express 4.0"
    assert out["memory_type"] == ""          # NAND is not system RAM


def test_gpu_rx_7800_xt():
    out = extract_compat(row("Skjermkort", "ASUS Radeon RX 7800 XT", {
        "Minne": {"Minnetype for grafikkort": "GDDR6"},
        "Energihåndtering": {"Minimum strømforsyning": "750 W"},
        "Vekt og dimensjoner": {"Lengde": "319,8 mm"},
    }))
    assert out["type"] == "gpu"
    assert out["length_mm"] == "319.8"
    assert out["min_psu_w"] == "750"
    assert out["memory_type"] == ""          # GDDR6 is not system RAM


def test_hdd_without_spec_table():
    out = extract_compat(row("Interne harddisker", "Seagate Barracuda 6TB 3.5 SATA", {}))
    assert out["type"] == "hdd"
    assert out["has_specs"] == "no"


def test_ram_type_from_category_when_specs_lack_it():
    out = extract_compat(row("DDR5 RAM", "Kingston Fury 32GB", {}))
    assert (out["type"], out["memory_type"]) == ("ram", "DDR5")


def test_psu_watt_from_name():
    out = extract_compat(row("Strømforsyning", "Corsair RM850x 850W 80+ Gold", {}))
    assert (out["type"], out["psu_w"]) == ("psu", "850")


def test_ram_kingston_fury_beast():
    out = extract_compat(row("DDR5 RAM", "Kingston FURY Beast RGB 32GB 6000MHz DDR5 (2x 16GB)", {
        "Egenskaper": {"Internminne": "32 GB", "Memory layout (modules x størrelse)": "2 x 16 GB",
                       "Internminnetype": "DDR5", "Overføringshastighet av minnedata": "6000 MT/s"},
    }))
    assert out["memory_type"] == "DDR5"
    assert (out["ram_gb"], out["ram_modules"], out["ram_speed_mts"]) == ("32", "2", "6000")


def test_psu_msi_from_total_strom():
    out = extract_compat(row("Strømforsyning", "MSI MAG A750GL PCIE5 750W Gold", {
        "Energihåndtering": {"Total strøm": "750 W", "Kombinert strøm (+12V)": "744 W"},
    }))
    assert out["psu_w"] == "750"


def test_case_nzxt_without_specs_uses_name():
    out = extract_compat(row("Kabinett & strømforsyning",
                             "NZXT - H series H5 Elite - mid tower - utvidet ATX (E-ATX)", {}))
    assert out["type"] == "case"
    assert out["form_factor"] == "E-ATX, ATX"
    assert out["has_specs"] == "no"


def test_cooler_noctua_without_specs_uses_name():
    out = extract_compat(row("Prosessorkjøling", "Noctua - NH-D15 G2 CPU Kjøler AM5, LGA 1700, 300-1500 RPM", {}))
    assert out["socket"] == "AM5, LGA1700"


@pytest.mark.parametrize("name, expected", [
    ("Fractal Design North - Micro-ATX", "Micro-ATX"),
    ("Cooler Master NR200P Mini-ITX", "Mini-ITX"),
    ("Corsair 4000D Airflow ATX mid tower", "ATX"),
    ("Some case without size", ""),
])
def test_form_factor_from_name(name, expected):
    from build_ai_file import form_factor_from_name
    assert form_factor_from_name(name) == expected


# ---------- the "missing" column: what the AI must not guess ----------

def test_missing_lists_the_gaps_for_the_real_products():
    # Same data as the first typed run
    case = extract_compat(row("Kabinett & strømforsyning", "NZXT H5 Elite - mid tower - utvidet ATX (E-ATX)", {}))
    cooler = extract_compat(row("Prosessorkjøling", "Noctua NH-D15 G2 CPU Kjøler AM5, LGA 1700", {}))
    hdd = extract_compat(row("Interne harddisker", "Seagate Barracuda 6TB 3.5 SATA", {}))
    assert case["missing"] == "case_max_gpu_mm, case_max_cooler_mm"   # form factor came from the name
    assert cooler["missing"] == "cooler_height_mm"                      # socket came from the name
    assert hdd["missing"] == "interface, drive_size"


def test_missing_is_empty_when_everything_is_known():
    gpu = extract_compat(row("Skjermkort", "RX 7800 XT", {
        "Energihåndtering": {"Minimum strømforsyning": "750 W"},
        "Vekt og dimensjoner": {"Lengde": "319,8 mm"},
    }))
    pc = extract_compat(row("Stasjonær PC", "Lenovo ThinkCentre", {}))
    assert gpu["missing"] == ""
    assert pc["missing"] == ""                 # a complete PC has nothing to fit together


def test_case_and_cooler_sizes_when_specs_exist():
    case = extract_compat(row("Kabinett & strømforsyning", "Some ATX case", {
        "Design": {"Maks. lengde grafikkort": "400 mm", "Maks. høyde CPU-kjøler": "165 mm"},
    }))
    cooler = extract_compat(row("Prosessorkjøling", "Some cooler AM5", {
        "Vekt og dimensjoner": {"Høyde": "168 mm"},
    }))
    assert (case["case_max_gpu_mm"], case["case_max_cooler_mm"], case["missing"]) == ("400", "165", "")
    assert (cooler["cooler_height_mm"], cooler["missing"]) == ("168", "")


def test_nuc_kit_in_case_category_is_a_pc():
    # Real row from the first run: Multicom lists NUC kits under "Kabinett & strømforsyning".
    nuc = extract_compat(row("Kabinett & strømforsyning",
                             "Intel - Next Unit of Computing Kit 9 Extreme Compute Element - NUC9i9QNB", {
        "Prosessor": {"Prosessorprodusent": "Intel", "Prosessormodell": "i9-9980HK"},
        "Minne": {"Internminnetype": "DDR4-SDRAM", "Minnespor": "2x SO-DIMM"},
    }))
    assert nuc["type"] == "pc"
    assert nuc["missing"] == ""


@pytest.mark.parametrize("name", [
    "Intel NUC 13 Pro Kit NUC13ANHi5",
    "ASUS ExpertCenter PN64 barebone",
    "Some mini PC kit",
])
def test_computer_without_specs_in_case_category_is_a_pc(name):
    assert extract_compat(row("Kabinett & strømforsyning", name, {}))["type"] == "pc"


def test_mini_itx_case_stays_a_case():
    case = extract_compat(row("Kabinett & strømforsyning", "Fractal Design Terra - Mini-ITX", {}))
    assert case["type"] == "case"


def test_sata_ssd_does_not_need_m2_size():
    ssd = extract_compat(row("Intern SSD", 'Samsung 870 EVO 1TB 2.5" SATA', {
        "Egenskaper": {"SSD-formfaktor": "2.5\"", "Videoopptaksgrensesnitt": "Serial ATA III"},
    }))
    assert ssd["missing"] == ""


def test_row_without_category_has_no_type():
    # Rows from the first run were saved before the category was stored
    assert extract_compat(row("", "Something", {}))["type"] == ""


# ---------- the saved Gigabyte page, end to end ----------

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "gigabyte.html")


@pytest.mark.skipif(not os.path.exists(FIXTURE), reason="run: python save_fixture.py gigabyte")
def test_real_gigabyte_page_compat():
    with open(FIXTURE, encoding="utf-8") as f:
        raw = parse_product_html(f.read(), "gigabyte")
    raw["category"] = "Hovedkort"
    out = extract_compat(raw)
    assert out["socket"] == "LGA1851"
    assert out["memory_type"] == "DDR5"
    assert out["form_factor"] == "ATX"
    assert out["m2_slots"] == "4"


# ---------- coolers: socket list and water vs air (second real run, 50 products) ----------

def test_cooler_sockets_from_name_are_added_to_an_outdated_spec_list():
    # Multicom's spec table for the NH-D15 lists only old sockets; the name has the current ones.
    out = extract_compat(row("Prosessorkjøling",
        "Noctua - NH-D15 CPU cooler 2x140mm Intel LGA1700, LGA1200, LGA1151 & AMD AM5, AM4", {
        "Ytelse": {"Støttede prosessorkontakter": "Socket AM2, Socket AM3, LGA 1151 (kontakt H4), LGA 2011-v3 (Socket R)"},
        "Vekt og dimensjoner": {"Høyde": "165 mm"},
    }))
    sockets = out["socket"].split(", ")
    assert {"AM5", "AM4", "LGA1700", "LGA1200", "LGA1151", "AM2", "AM3", "LGA2011"} == set(sockets)
    assert sockets.count("LGA1151") == 1
    assert (out["cooler_kind"], out["cooler_height_mm"]) == ("air", "165")


def test_water_cooler_height_is_not_read_as_cooler_height():
    # "Høyde 277 mm" on an AIO is the radiator length, not the height above the CPU.
    out = extract_compat(row("Vannkjøling", "be quiet! - Silent Loop 3 - 240mm 2x120mm vannkjøling", {
        "Ytelse": {"Støttede prosessorkontakter": "LGA 1700, AM4, Sokkel AM5"},
        "Vekt og dimensjoner": {"Høyde": "277 mm", "Radiatordybde": "27,7 cm"},
    }))
    assert out["type"] == "cooler"
    assert out["cooler_kind"] == "water"
    assert out["cooler_height_mm"] == ""
    assert out["missing"] == ""                # height is not needed for a water cooler


@pytest.mark.parametrize("category, name, specs", [
    ("Prosessorkjøling", "Arctic - Liquid Freezer III Pro 360 uten RGB (Black) 3x 120mm", {}),
    ("Prosessorkjøling", "ASUS - ROG RYUO IV SLC 360 ARGB WHT", {"Design": {"Radiatormateriale": "Aluminium"}}),
    ("Prosessorkjøling", "Some AIO 240", {}),
])
def test_water_cooler_found_by_name_or_radiator_spec(category, name, specs):
    assert extract_compat(row(category, name, specs))["cooler_kind"] == "water"


def test_cooler_kind_only_for_coolers():
    assert extract_compat(row("Prosessor", "AMD Ryzen 7 9700X", {}))["cooler_kind"] == ""
