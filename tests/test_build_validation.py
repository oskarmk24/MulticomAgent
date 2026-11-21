import json
from typing import Any, List, Optional

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from multicom_agent.agent.graph import create_agent_graph
from multicom_agent.agent.specialist import specialist_search, specialist_validate_build
from multicom_agent.db.products import clear_product_cache
from multicom_agent.tools.compatibility import check_build_compatibility, find_products, get_product_info


@pytest.fixture
def sample_catalog(tmp_path, monkeypatch):
    products = [
        {
            "id": "MC-CPU-1",
            "navn": "AMD Ryzen 7 7800X3D",
            "kategori": "CPU",
            "pris": 4500,
            "spesifikasjoner": {
                "socket_type": "AM5",
                "minnetype": "DDR5",
                "cpu_power_w": 120,
                "lagerstatus": "På lager",
            },
            "url": "https://www.multicom.no/p1",
        },
        {
            "id": "MC-CPU-14700K",
            "navn": "Intel Core i7-14700K",
            "kategori": "CPU",
            "pris": 4300,
            "spesifikasjoner": {"socket_type": "LGA 1700", "lagerstatus": "På lager"},
            "url": "https://www.multicom.no/p1b",
        },
        {
            "id": "MC-CPU-14700KF",
            "navn": "Intel Core i7-14700KF",
            "kategori": "CPU",
            "pris": 4100,
            "spesifikasjoner": {"socket_type": "LGA 1700", "lagerstatus": "På lager"},
            "url": "https://www.multicom.no/p1c",
        },
        {
            "id": "MC-MB-1",
            "navn": "ASUS TUF B650 ATX",
            "kategori": "Hovedkort",
            "pris": 2200,
            "spesifikasjoner": {
                "socket_type": "AM5",
                "minnetype": "DDR5",
                "ram_slots": 4,
                "max_ram_gb": 192,
                "form_factor": "ATX",
                "m2_slots": 3,
                "lagerstatus": "På lager",
            },
            "url": "https://www.multicom.no/p2",
        },
        {
            "id": "MC-MB-EATX",
            "navn": "ASUS ROG X870E E-ATX",
            "kategori": "Hovedkort",
            "pris": 5500,
            "spesifikasjoner": {
                "socket_type": "AM5",
                "minnetype": "DDR5",
                "ram_slots": 4,
                "form_factor": "E-ATX",
                "m2_slots": 4,
                "lagerstatus": "På lager",
            },
            "url": "https://www.multicom.no/p2b",
        },
        {
            "id": "MC-MB-LGA",
            "navn": "MSI Z790 LGA 1700",
            "kategori": "Hovedkort",
            "pris": 2500,
            "spesifikasjoner": {
                "socket_type": "LGA 1700",
                "minnetype": "DDR5",
                "ram_slots": 4,
                "form_factor": "ATX",
                "m2_slots": 3,
                "lagerstatus": "På lager",
            },
            "url": "https://www.multicom.no/p2c",
        },
        {
            "id": "MC-RAM-DDR5",
            "navn": "Kingston FURY 32GB DDR5",
            "kategori": "RAM",
            "pris": 1300,
            "spesifikasjoner": {
                "minnetype": "DDR5",
                "ram_gb": 32,
                "ram_modules": 2,
                "lagerstatus": "På lager",
            },
            "url": "https://www.multicom.no/p3",
        },
        {
            "id": "MC-RAM-DDR4",
            "navn": "Corsair Vengeance 16GB DDR4",
            "kategori": "RAM",
            "pris": 600,
            "spesifikasjoner": {
                "minnetype": "DDR4",
                "ram_gb": 16,
                "ram_modules": 2,
                "lagerstatus": "På lager",
            },
            "url": "https://www.multicom.no/p3b",
        },
        {
            "id": "MC-GPU-1",
            "navn": "RTX 4070 Super",
            "kategori": "GPU",
            "pris": 7200,
            "spesifikasjoner": {
                "length_mm": 300,
                "min_psu_w": 650,
                "lagerstatus": "På lager",
            },
            "url": "https://www.multicom.no/p4",
        },
        {
            "id": "MC-PSU-750",
            "navn": "MSI MAG 750W",
            "kategori": "PSU",
            "pris": 1100,
            "spesifikasjoner": {
                "watt": 750,
                "lagerstatus": "På lager",
            },
            "url": "https://www.multicom.no/p5",
        },
        {
            "id": "MC-PSU-500",
            "navn": "Budget 500W PSU",
            "kategori": "PSU",
            "pris": 550,
            "spesifikasjoner": {
                "watt": 500,
                "lagerstatus": "På lager",
            },
            "url": "https://www.multicom.no/p5b",
        },
        {
            "id": "MC-PSU-200",
            "navn": "Tiny 200W PSU",
            "kategori": "PSU",
            "pris": 300,
            "spesifikasjoner": {
                "watt": 200,
            },
            "url": "https://www.multicom.no/p5c",
        },
        {
            "id": "MC-CASE-ATX",
            "navn": "NZXT H5 Flow ATX",
            "kategori": "Kabinett",
            "pris": 1000,
            "spesifikasjoner": {
                "form_factor": "ATX",
                "case_max_gpu_mm": 365,
                "case_max_cooler_mm": 165,
                "lagerstatus": "På lager",
            },
            "url": "https://www.multicom.no/p6",
        },
        {
            "id": "MC-CASE-SMALL",
            "navn": "Compact Case",
            "kategori": "Kabinett",
            "pris": 800,
            "spesifikasjoner": {
                "form_factor": "ATX",
                "case_max_gpu_mm": 280,
                "case_max_cooler_mm": 150,
                "lagerstatus": "På lager",
            },
            "url": "https://www.multicom.no/p6b",
        },
        {
            "id": "MC-CASE-NOSPEC",
            "navn": "Kabinett Uten Spec",
            "kategori": "Kabinett",
            "pris": 900,
            "spesifikasjoner": {
                "form_factor": "ATX",
                "mangler": ["case_max_gpu_mm", "case_max_cooler_mm"],
                "lagerstatus": "På lager",
            },
            "url": "https://www.multicom.no/p6c",
        },
        {
            "id": "MC-COOLER-1",
            "navn": "Noctua NH-U12S",
            "kategori": "Kjøler",
            "pris": 800,
            "spesifikasjoner": {
                "socket_type": "AM5, LGA 1700",
                "cooler_height_mm": 158,
                "lagerstatus": "På lager",
            },
            "url": "https://www.multicom.no/p7",
        },
        {
            "id": "MC-COOLER-AIO",
            "navn": "be quiet! Pure Loop 2 240mm",
            "kategori": "Kjøler",
            "pris": 1100,
            "spesifikasjoner": {
                "socket_type": "AM5, LGA 1700",
                "cooler_type": "vannkjøling",
                "lagerstatus": "På lager",
            },
            "url": "https://www.multicom.no/p7b",
        },
        {
            "id": "MC-SSD-1",
            "navn": "Samsung 990 PRO 1TB M.2",
            "kategori": "SSD",
            "pris": 1200,
            "spesifikasjoner": {
                "interface": "PCI Express 4.0",
                "m2_size": 2280,
                "lagerstatus": "På lager",
            },
            "url": "https://www.multicom.no/p8",
        },
    ]
    data_file = tmp_path / "catalog.json"
    data_file.write_text(json.dumps(products), encoding="utf-8")
    monkeypatch.setenv("PRODUKTDATA_PATH", str(data_file))
    clear_product_cache()
    yield
    clear_product_cache()


def test_full_build_compatible(sample_catalog):
    res = check_build_compatibility([
        "MC-CPU-1",
        "MC-MB-1",
        "MC-RAM-DDR5",
        "MC-GPU-1",
        "MC-PSU-750",
        "MC-CASE-ATX",
        "MC-COOLER-1",
        "MC-SSD-1",
    ])
    assert res["status"] == "COMPATIBLE"
    assert res["compatible"] is True
    assert res["fully_verified"] is True
    assert res["total_price"] == 4500 + 2200 + 1300 + 7200 + 1100 + 1000 + 800 + 1200
    assert len(res["checks"]) >= 8
    assert all(c["status"] == "PASS" for c in res["checks"])


def test_build_detects_ram_gpu_case_cooler_psu_failures(sample_catalog):
    res = check_build_compatibility([
        "MC-CPU-1",
        "MC-MB-EATX",
        "MC-RAM-DDR4",
        "MC-GPU-1",
        "MC-PSU-500",
        "MC-CASE-SMALL",
        "MC-COOLER-1",
    ])
    assert res["status"] == "INCOMPATIBLE"
    assert res["compatible"] is False
    failed_rules = {c["rule"] for c in res["checks"] if c["status"] == "FAIL"}
    assert "Minnetype (RAM / Hovedkort)" in failed_rules
    assert "Minnetype (RAM / CPU)" in failed_rules
    assert "Formfaktor (Hovedkort / Kabinett)" in failed_rules
    assert "GPU-lengde (GPU / Kabinett)" in failed_rules
    assert "Kjølerhøyde (Kjøler / Kabinett)" in failed_rules
    assert "Strømforsyning (PSU / GPU)" in failed_rules


def test_build_marks_missing_specs_as_unverified(sample_catalog):
    val = specialist_validate_build(["MC-GPU-1", "MC-CASE-NOSPEC"])
    assert val["status"] == "UNVERIFIED"
    assert val["compatible"] is False
    assert val["fully_verified"] is False
    assert "VALIDATION RESULT: UNVERIFIED" in val["report"]
    assert "case_max_gpu_mm" in val["report"]


def test_build_socket_mismatch_suggests_alternative_motherboard(sample_catalog):
    val = specialist_validate_build(["MC-CPU-1", "MC-MB-LGA"])
    assert val["status"] == "INCOMPATIBLE"
    assert val["suggested_alternative"] is not None
    assert "AM5" in val["report"]


def test_specialist_search_formats_non_cpu_specs_and_missing_fields(sample_catalog):
    gpu_out = specialist_search(category="GPU")
    assert "Lengde: 300 mm" in gpu_out
    assert "Min. PSU: 650 W" in gpu_out

    case_out = specialist_search(category="Kabinett")
    assert "IKKE VERIFISERT (data mangler): case_max_gpu_mm, case_max_cooler_mm" in case_out


class _BuildCheckLLM(BaseChatModel):
    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[Any] = None,
        **kwargs: Any,
    ) -> ChatResult:
        last = messages[-1]
        if isinstance(last, ToolMessage):
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content=f"Validert:\n{last.content}"))])
        call = AIMessage(
            content="",
            tool_calls=[{
                "id": "call_build",
                "name": "validate_build",
                "args": {"parts": ["MC-GPU-1", "MC-CASE-ATX", "MC-PSU-750"]},
            }],
        )
        return ChatResult(generations=[ChatGeneration(message=call)])

    def bind_tools(self, tools: Any, **kwargs: Any) -> Any:
        return self

    @property
    def _llm_type(self) -> str:
        return "mock_build_llm"


def test_graph_routes_validate_build_to_specialist(sample_catalog):
    graph = create_agent_graph(llm=_BuildCheckLLM())
    final = graph.invoke({"messages": [HumanMessage(content="Passer RTX 4070 i NZXT H5 med 750W PSU?")]})
    val = final["last_validation"]
    assert val is not None
    assert val["kind"] == "build"
    assert val["status"] == "COMPATIBLE"
    assert val["total_price"] == 7200 + 1000 + 1100


def test_in_stock_only_excludes_unknown_stock(sample_catalog):
    ids = {p["id"] for p in find_products(category="PSU", in_stock_only=True)}
    assert "MC-PSU-200" not in ids  # no lagerstatus in the data
    assert {"MC-PSU-750", "MC-PSU-500"} <= ids


def test_psu_without_gpu_includes_rest_of_system(sample_catalog):
    # 200 W covers the CPU's 120 W alone, but not CPU + the rest of the machine.
    res = check_build_compatibility(["MC-CPU-1", "MC-PSU-200"])
    psu_check = next(c for c in res["checks"] if c["rule"] == "Strømforsyning (PSU / CPU)")
    assert psu_check["status"] == "FAIL"
    assert "Skjermkort er ikke tatt med" in psu_check["message"]

    res_ok = check_build_compatibility(["MC-CPU-1", "MC-PSU-500"])
    assert res_ok["status"] == "COMPATIBLE"


def test_ambiguous_part_name_is_not_guessed(sample_catalog):
    val = specialist_validate_build(["MC-CPU-1", "DDR"])
    assert val["status"] == "UNVERIFIED"
    assert val["compatible"] is False
    assert all(p["kategori"] != "RAM" for p in val["parts"])
    assert "Flertydig" in val["report"]
    assert "MC-RAM-DDR5" in val["report"] and "MC-RAM-DDR4" in val["report"]


def test_exact_product_name_resolves_even_if_other_names_contain_it(sample_catalog):
    res = check_build_compatibility(["AMD Ryzen 7 7800X3D", "ASUS TUF B650 ATX"])
    assert res["ambiguous"] == {}
    assert [p["id"] for p in res["parts"]] == ["MC-CPU-1", "MC-MB-1"]


def test_whole_model_number_beats_longer_names(sample_catalog):
    # "14700K" is also a substring of "14700KF"; the exact model word decides.
    res = check_build_compatibility(["Intel Core i7-14700K", "MSI Z790 LGA 1700"])
    assert res["ambiguous"] == {}
    assert res["parts"][0]["id"] == "MC-CPU-14700K"
    assert res["status"] == "COMPATIBLE"

    vague = check_build_compatibility(["i7-14700", "MSI Z790 LGA 1700"])
    assert "i7-14700" in vague["ambiguous"]


# ---------- Max RAM capacity: OK, FEIL or IKKE VERIFISERT, like every other rule (ADR 0003) ----------

def _max_ram_check(res):
    return next(c for c in res["checks"] if c["rule"] == "Maks RAM-kapasitet")


def test_max_ram_within_limit_is_ok(sample_catalog):
    check = _max_ram_check(check_build_compatibility(["MC-RAM-DDR5", "MC-MB-1"]))
    assert check["status"] == "PASS"
    assert "32 GB" in check["message"] and "192 GB" in check["message"]


def test_max_ram_unknown_is_unverified_not_silent(sample_catalog):
    # The E-ATX board has no max_ram_gb in the data
    res = check_build_compatibility(["MC-RAM-DDR5", "MC-MB-EATX"])
    check = _max_ram_check(res)
    assert check["status"] == "UNVERIFIED"
    assert "max_ram_gb" in check["message"]
    assert res["status"] == "UNVERIFIED"


def test_max_ram_over_limit_fails(sample_catalog, monkeypatch):
    from multicom_agent.db import products as db
    catalog = db.get_all_products()
    board = next(p for p in catalog if p.id == "MC-MB-1")
    monkeypatch.setitem(board.spesifikasjoner, "max_ram_gb", 16)
    check = _max_ram_check(check_build_compatibility(["MC-RAM-DDR5", "MC-MB-1"]))
    assert check["status"] == "FAIL"
    assert "32 GB" in check["message"] and "16 GB" in check["message"]


def test_search_with_budget_shows_best_parts_within_budget(sample_catalog):
    report = specialist_search(category="CPU", max_price=4400)
    lines = report.splitlines()
    assert "viser 2 av 2 treff (dyreste innenfor budsjettet først)" in lines[0]
    assert "Intel Core i7-14700K |" in lines[1]          # 4300 kr before the 4100 kr KF
    assert "Intel Core i7-14700KF |" in lines[2]


def test_search_min_price(sample_catalog):
    report = specialist_search(category="CPU", min_price=4400)
    assert "AMD Ryzen 7 7800X3D" in report
    assert "i7-14700K" not in report


def test_water_cooler_is_not_checked_by_height_against_the_case(sample_catalog):
    # An AIO's radiator mounts on a case fan slot; the case's max cooler height does not apply.
    res = check_build_compatibility(["MC-COOLER-AIO", "MC-CASE-SMALL", "MC-CPU-1"])
    rules = {c["rule"]: c for c in res["checks"]}
    assert "Kjølerhøyde (Kjøler / Kabinett)" not in rules
    radiator = rules["Radiatorplass (Kjøler / Kabinett)"]
    assert radiator["status"] == "UNVERIFIED"
    assert "radiator" in radiator["message"].lower()
    assert rules["Kjølersokkel (CPU)"]["status"] == "PASS"
    assert res["status"] == "UNVERIFIED"


@pytest.mark.parametrize("cooler", [
    "Noctua NH-U12S (MC-COOLER-1)",          # seen from gemma4 in the app: name, then the number in brackets
    "Den med varenummer MC-COOLER-1",
    "mc-cooler-1, takk",
])
def test_product_number_inside_text_is_recognised(sample_catalog, cooler):
    res = check_build_compatibility([cooler, "MC-CPU-1"])
    assert res["not_found"] == []
    assert res["status"] == "COMPATIBLE"
    assert get_product_info(cooler)["id"] == "MC-COOLER-1"


def test_two_product_numbers_in_one_part_are_not_guessed(sample_catalog):
    res = check_build_compatibility(["MC-COOLER-1 eller MC-COOLER-AIO", "MC-CPU-1"])
    assert res["status"] != "COMPATIBLE"
