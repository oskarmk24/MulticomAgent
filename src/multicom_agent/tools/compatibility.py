import re
from typing import Any, Literal, Optional, Sequence
from pydantic import BaseModel
from multicom_agent.db.products import Product, get_all_products

class CompatibilityResult(BaseModel):
    compatible: bool
    reason: str
    cpu_name: Optional[str] = None
    motherboard_name: Optional[str] = None
    socket_type: Optional[str] = None
    cpu_socket: Optional[str] = None
    motherboard_socket: Optional[str] = None
    total_price: Optional[int] = None
    cpu_id: Optional[str] = None
    motherboard_id: Optional[str] = None

def _normalize_tokens(text: str) -> list[str]:
    return [t.lower() for t in re.split(r"[\s\-_,./+]+", text) if t]

def _find_product(query: str, category: Optional[str] = None) -> Optional[Product]:
    cleaned = query.strip()
    if not cleaned:
        return None

    products = get_all_products()
    if category:
        products = [p for p in products if p.kategori.lower() == category.lower()]

    # 1. Exact ID match (case-insensitive)
    for p in products:
        if p.id.lower() == cleaned.lower():
            return p

    # 2. Token match on product name
    query_tokens = _normalize_tokens(cleaned)
    matches: list[tuple[int, int, Product]] = []

    for p in products:
        name_tokens = set(_normalize_tokens(p.navn))
        matching_count = sum(1 for t in query_tokens if t in name_tokens or any(t in nt for nt in name_tokens))
        
        # If all query tokens matched somewhere in the name
        if matching_count == len(query_tokens):
            # Prefer higher match count and shorter name length
            matches.append((matching_count, -len(p.navn), p))

    if matches:
        matches.sort(key=lambda m: (m[0], m[1]), reverse=True)
        return matches[0][2]

    # 3. Fallback: Substring search in name
    lower_query = cleaned.lower()
    for p in products:
        if lower_query in p.navn.lower():
            return p

    return None

def get_product_info(query: str) -> Optional[dict[str, Any]]:
    """Search for a product by exact ID or fuzzy name and return its specifications."""
    product = _find_product(query)
    if product:
        return product.model_dump()
    return None

def search_products(query: str, category: Optional[str] = None) -> list[dict[str, Any]]:
    """Search for products matching a text query in name, socket or specs."""
    cleaned = query.strip().lower()
    products = get_all_products()
    if category:
        products = [p for p in products if p.kategori.lower() == category.lower()]

    results: list[dict[str, Any]] = []
    for p in products:
        name_match = cleaned in p.navn.lower()
        socket_match = cleaned in p.socket_type.lower()
        if name_match or socket_match:
            results.append(p.model_dump())
    return results

def find_products(
    category: Optional[str] = None,
    max_price: Optional[int] = None,
    socket: Optional[str] = None,
    in_stock_only: bool = False,
    query: Optional[str] = None,
    limit: int = 8,
) -> list[dict[str, Any]]:
    """Filter the product catalogue deterministically and return the cheapest hits first."""
    products = get_all_products()

    def _norm(text: str) -> str:
        return re.sub(r"\s+", "", text).upper()

    if category:
        products = [p for p in products if p.kategori.lower() == category.lower()]
    if max_price:
        products = [p for p in products if p.pris <= max_price]
    if socket:
        products = [p for p in products if _norm(p.socket_type) == _norm(socket)]
    if in_stock_only:
        products = [p for p in products if p.spesifikasjoner.get("lagerstatus", "På lager") == "På lager"]
    if query:
        tokens = _normalize_tokens(query)
        products = [p for p in products if all(t in p.navn.lower() for t in tokens)]

    products.sort(key=lambda p: p.pris)
    return [p.model_dump() for p in products[:limit]]

def _resolve_component(query: str, expected_category: str) -> tuple[Optional[Product], Optional[str]]:
    prod = _find_product(query, category=expected_category) or _find_product(query)
    if prod is None:
        cat_label = "prosessor (CPU)" if expected_category == "CPU" else "hovedkort"
        return None, f"Fant ikke {cat_label} med ID eller søketreff '{query}'. Ugyldig referanse."
    if prod.kategori != expected_category:
        return None, f"Produktet '{prod.navn}' ({prod.id}) er registrert som {prod.kategori}, ikke {expected_category}."
    return prod, None

def check_compatibility(cpu_id: str, motherboard_id: str) -> dict[str, Any]:
    """Deterministically check socket compatibility between a CPU and a motherboard."""
    cpu, error_cpu = _resolve_component(cpu_id, "CPU")
    if error_cpu or cpu is None:
        return CompatibilityResult(compatible=False, reason=error_cpu or "").model_dump()

    motherboard, error_mb = _resolve_component(motherboard_id, "Hovedkort")
    if error_mb or motherboard is None:
        return CompatibilityResult(compatible=False, reason=error_mb or "").model_dump()

    cpu_socket = cpu.socket_type.strip().upper()
    mb_socket = motherboard.socket_type.strip().upper()

    if not cpu_socket or not mb_socket:
        return CompatibilityResult(
            compatible=False,
            cpu_name=cpu.navn,
            motherboard_name=motherboard.navn,
            cpu_socket=cpu_socket or None,
            motherboard_socket=mb_socket or None,
            reason="Mangler socket-informasjon på en eller begge komponenter for å kunne avgjøre kompatibilitet.",
        ).model_dump()

    if cpu_socket == mb_socket:
        return CompatibilityResult(
            compatible=True,
            cpu_id=cpu.id,
            motherboard_id=motherboard.id,
            cpu_name=cpu.navn,
            motherboard_name=motherboard.navn,
            cpu_socket=cpu_socket,
            motherboard_socket=mb_socket,
            socket_type=cpu_socket,
            total_price=cpu.pris + motherboard.pris,
            reason=f"Kompatible! Både {cpu.navn} og {motherboard.navn} benytter socket {cpu_socket}.",
        ).model_dump()
    else:
        return CompatibilityResult(
            compatible=False,
            cpu_id=cpu.id,
            motherboard_id=motherboard.id,
            cpu_name=cpu.navn,
            motherboard_name=motherboard.navn,
            cpu_socket=cpu_socket,
            motherboard_socket=mb_socket,
            socket_type=None,
            total_price=None,
            reason=f"Inkompatible: {cpu.navn} bruker socket {cpu_socket}, mens {motherboard.navn} har socket {mb_socket}. De fysiske soklene passer ikke sammen.",
        ).model_dump()


_FORM_FACTOR_RANK = {
    "MINI-ITX": 1,
    "MICRO-ATX": 2,
    "ATX": 3,
    "E-ATX": 4,
}


def _norm_socket(text: str) -> str:
    return re.sub(r"\s+", "", text or "").upper()


def _split_csv_tokens(text: str) -> list[str]:
    return [part.strip() for part in (text or "").split(",") if part.strip()]


def _parse_sockets(product: Product) -> list[str]:
    return [_norm_socket(s) for s in _split_csv_tokens(product.socket_type)]


def _parse_memory_types(product: Product) -> list[str]:
    return [m.upper() for m in _split_csv_tokens(product.minnetype)]


def _parse_form_factors(text: str) -> list[str]:
    """Extract canonical board form factors without confusing E-ATX/Micro-ATX with ATX."""
    remaining = text or ""
    found: list[str] = []
    patterns = [
        ("E-ATX", r"\b(?:E-?ATX|utvidet\s+ATX)\b"),
        ("MICRO-ATX", r"\b(?:micro-?ATX|mATX|µATX)\b"),
        ("MINI-ITX", r"\bmini-?ITX\b"),
        ("ATX", r"(?<![\w-])ATX\b"),
    ]
    for label, pattern in patterns:
        if re.search(pattern, remaining, re.I):
            found.append(label)
            remaining = re.sub(pattern, " ", remaining, flags=re.I)
    return found


def _spec_number(product: Product, key: str) -> Optional[float]:
    val = product.spesifikasjoner.get(key)
    if val in (None, ""):
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _check_item(
    pair: str,
    rule: str,
    status: Literal["PASS", "FAIL", "UNVERIFIED"],
    message: str,
) -> dict[str, str]:
    return {"pair": pair, "rule": rule, "status": status, "message": message}


def _unverified_missing(pair: str, rule: str, missing_parts: list[str]) -> dict[str, str]:
    joined = "; ".join(missing_parts)
    return _check_item(
        pair,
        rule,
        "UNVERIFIED",
        f"Kan ikke verifisere {rule.lower()} ({joined}). Kunden må kontrollere spesifikasjonene hos produsenten.",
    )


def _check_cpu_and_motherboard(cpu: Product, mb: Product) -> list[dict[str, str]]:
    checks: list[dict[str, str]] = []
    pair = f"{cpu.navn} + {mb.navn}"
    cpu_sock = _norm_socket(cpu.socket_type)
    mb_sock = _norm_socket(mb.socket_type)
    if not cpu_sock or not mb_sock:
        missing = [p for p, v in [(f"{cpu.navn} mangler socket_type", cpu_sock), (f"{mb.navn} mangler socket_type", mb_sock)] if not v]
        checks.append(_unverified_missing(pair, "Sokkel (CPU / Hovedkort)", missing))
    elif cpu_sock == mb_sock:
        checks.append(_check_item(pair, "Sokkel (CPU / Hovedkort)", "PASS", f"Begge bruker sokkel {cpu.socket_type}."))
    else:
        checks.append(_check_item(pair, "Sokkel (CPU / Hovedkort)", "FAIL", f"Ulik sokkel: CPU har {cpu.socket_type}, hovedkort har {mb.socket_type}."))
    return checks


def _check_ram_and_board(ram: Product, mb: Product) -> list[dict[str, str]]:
    checks: list[dict[str, str]] = []
    pair = f"{ram.navn} + {mb.navn}"
    ram_types = _parse_memory_types(ram)
    mb_types = _parse_memory_types(mb)
    if not ram_types or not mb_types:
        missing = [p for p, v in [(f"{ram.navn} mangler minnetype", ram_types), (f"{mb.navn} mangler minnetype", mb_types)] if not v]
        checks.append(_unverified_missing(pair, "Minnetype (RAM / Hovedkort)", missing))
    elif set(ram_types) & set(mb_types):
        shared = ", ".join(sorted(set(ram_types) & set(mb_types)))
        checks.append(_check_item(pair, "Minnetype (RAM / Hovedkort)", "PASS", f"Minnetype {shared} passer sammen."))
    else:
        checks.append(_check_item(pair, "Minnetype (RAM / Hovedkort)", "FAIL", f"Feil minnetype: RAM er {', '.join(ram_types)}, mens hovedkortet krever {', '.join(mb_types)}."))

    ram_mods = _spec_number(ram, "ram_modules")
    mb_slots = _spec_number(mb, "ram_slots")
    if ram_mods is not None and mb_slots is not None:
        if ram_mods <= mb_slots:
            checks.append(_check_item(pair, "Minnespor (RAM / Hovedkort)", "PASS", f"{int(ram_mods)} minnebrikker passer i {int(mb_slots)} spor."))
        else:
            checks.append(_check_item(pair, "Minnespor (RAM / Hovedkort)", "FAIL", f"RAM-settet har {int(ram_mods)} brikker, men hovedkortet har bare {int(mb_slots)} minnespor."))
    else:
        missing = [p for p, v in [(f"{ram.navn} mangler ram_modules", ram_mods), (f"{mb.navn} mangler ram_slots", mb_slots)] if v is None]
        checks.append(_unverified_missing(pair, "Minnespor (RAM / Hovedkort)", missing))

    ram_gb = _spec_number(ram, "ram_gb")
    max_ram = _spec_number(mb, "max_ram_gb")
    if ram_gb is not None and max_ram is not None and ram_gb > max_ram:
        checks.append(_check_item(pair, "Maks RAM-kapasitet", "FAIL", f"RAM-settet er {int(ram_gb)} GB, men hovedkortet tillater maks {int(max_ram)} GB."))

    return checks


def _check_ram_and_cpu(ram: Product, cpu: Product) -> list[dict[str, str]]:
    pair = f"{ram.navn} + {cpu.navn}"
    ram_types = _parse_memory_types(ram)
    cpu_types = _parse_memory_types(cpu)
    if not ram_types or not cpu_types:
        missing = [p for p, v in [(f"{ram.navn} mangler minnetype", ram_types), (f"{cpu.navn} mangler minnetype", cpu_types)] if not v]
        return [_unverified_missing(pair, "Minnetype (RAM / CPU)", missing)]
    if set(ram_types) & set(cpu_types):
        shared = ", ".join(sorted(set(ram_types) & set(cpu_types)))
        return [_check_item(pair, "Minnetype (RAM / CPU)", "PASS", f"CPU og RAM fungerer sammen med {shared}.")]
    return [_check_item(pair, "Minnetype (RAM / CPU)", "FAIL", f"RAM er {', '.join(ram_types)}, mens prosessoren bare godtar {', '.join(cpu_types)}.")]


def _check_cooler_and_socket_target(cooler: Product, target: Product) -> list[dict[str, str]]:
    pair = f"{cooler.navn} + {target.navn}"
    cooler_socks = _parse_sockets(cooler)
    target_sock = _norm_socket(target.socket_type)
    if not cooler_socks or not target_sock:
        missing = [p for p, v in [(f"{cooler.navn} mangler socket_type", cooler_socks), (f"{target.navn} mangler socket_type", target_sock)] if not v]
        return [_unverified_missing(pair, f"Kjølersokkel ({target.kategori})", missing)]
    if target_sock in cooler_socks:
        return [_check_item(pair, f"Kjølersokkel ({target.kategori})", "PASS", f"Kjøleren passer sokkel {target.socket_type}.")]
    return [_check_item(pair, f"Kjølersokkel ({target.kategori})", "FAIL", f"Kjøleren passer {cooler.socket_type}, ikke {target.socket_type}.")]


def _check_motherboard_and_case(mb: Product, case: Product) -> list[dict[str, str]]:
    pair = f"{mb.navn} + {case.navn}"
    mb_ffs = _parse_form_factors(str(mb.spesifikasjoner.get("form_factor", "")))
    case_ffs = _parse_form_factors(str(case.spesifikasjoner.get("form_factor", "")))
    if not mb_ffs or not case_ffs:
        missing = [p for p, v in [(f"{mb.navn} mangler form_factor", mb_ffs), (f"{case.navn} mangler form_factor", case_ffs)] if not v]
        return [_unverified_missing(pair, "Formfaktor (Hovedkort / Kabinett)", missing)]
    mb_ff = mb_ffs[0]
    case_max_rank = max(_FORM_FACTOR_RANK.get(ff, 0) for ff in case_ffs)
    if mb_ff in case_ffs or _FORM_FACTOR_RANK.get(mb_ff, 99) <= case_max_rank:
        return [_check_item(pair, "Formfaktor (Hovedkort / Kabinett)", "PASS", f"Hovedkortets formfaktor ({mb_ff}) får plass i kabinettet ({', '.join(case_ffs)}).")]
    return [_check_item(pair, "Formfaktor (Hovedkort / Kabinett)", "FAIL", f"Hovedkortet er {mb_ff}, men kabinettet har bare plass til {', '.join(case_ffs)}.")]


def _check_dimension_limit(
    part: Product,
    part_key: str,
    case: Product,
    case_key: str,
    rule: str,
) -> list[dict[str, str]]:
    pair = f"{part.navn} + {case.navn}"
    part_mm = _spec_number(part, part_key)
    case_mm = _spec_number(case, case_key)
    if part_mm is None or case_mm is None:
        missing = [p for p, v in [(f"{part.navn} mangler {part_key}", part_mm), (f"{case.navn} mangler {case_key}", case_mm)] if v is None]
        return [_unverified_missing(pair, rule, missing)]
    if part_mm <= case_mm:
        return [_check_item(pair, rule, "PASS", f"{part_mm:g} mm får plass i kabinettet (maks {case_mm:g} mm).")]
    return [_check_item(pair, rule, "FAIL", f"For stor for kabinettet: {part_mm:g} mm overskrider kabinettets maksgrense på {case_mm:g} mm.")]


def _check_psu_against_parts(psu: Product, gpu: Optional[Product], cpu: Optional[Product]) -> list[dict[str, str]]:
    checks: list[dict[str, str]] = []
    psu_w = _spec_number(psu, "watt")
    if gpu is not None:
        pair = f"{psu.navn} + {gpu.navn}"
        min_psu = _spec_number(gpu, "min_psu_w")
        if psu_w is None or min_psu is None:
            missing = [p for p, v in [(f"{psu.navn} mangler watt", psu_w), (f"{gpu.navn} mangler min_psu_w", min_psu)] if v is None]
            checks.append(_unverified_missing(pair, "Strømforsyning (PSU / GPU)", missing))
        elif psu_w >= min_psu:
            checks.append(_check_item(pair, "Strømforsyning (PSU / GPU)", "PASS", f"{int(psu_w)} W oppfyller GPU-ens minimumskrav på {int(min_psu)} W."))
        else:
            checks.append(_check_item(pair, "Strømforsyning (PSU / GPU)", "FAIL", f"For svak strømforsyning: {int(psu_w)} W er under GPU-ens minimumskrav på {int(min_psu)} W."))
    elif cpu is not None:
        pair = f"{psu.navn} + {cpu.navn}"
        cpu_w = _spec_number(cpu, "cpu_power_w")
        if psu_w is None or cpu_w is None:
            missing = [p for p, v in [(f"{psu.navn} mangler watt", psu_w), (f"{cpu.navn} mangler cpu_power_w", cpu_w)] if v is None]
            checks.append(_unverified_missing(pair, "Strømforsyning (PSU / CPU)", missing))
        elif psu_w >= cpu_w:
            checks.append(_check_item(pair, "Strømforsyning (PSU / CPU)", "PASS", f"{int(psu_w)} W dekker prosessorens oppgitte effektbehov ({int(cpu_w)} W)."))
        else:
            checks.append(_check_item(pair, "Strømforsyning (PSU / CPU)", "FAIL", f"{int(psu_w)} W er lavere enn prosessorens effektbehov ({int(cpu_w)} W)."))
    return checks


def _check_ssd_and_board(ssd: Product, mb: Product) -> list[dict[str, str]]:
    pair = f"{ssd.navn} + {mb.navn}"
    is_m2 = bool(ssd.spesifikasjoner.get("m2_size")) or "m.2" in ssd.navn.lower()
    if not is_m2:
        return []
    m2_slots = _spec_number(mb, "m2_slots")
    if m2_slots is None:
        return [_unverified_missing(pair, "M.2-spor (SSD / Hovedkort)", [f"{mb.navn} mangler m2_slots"])]
    if m2_slots >= 1:
        return [_check_item(pair, "M.2-spor (SSD / Hovedkort)", "PASS", f"Hovedkortet har {int(m2_slots)} M.2-spor for SSD-en.")]
    return [_check_item(pair, "M.2-spor (SSD / Hovedkort)", "FAIL", "Hovedkortet mangler M.2-spor til denne SSD-en.")]


def _normalize_part_queries(part_queries: Sequence[str] | str) -> list[str]:
    if isinstance(part_queries, str):
        return [q.strip() for q in re.split(r"[,;\n]+", part_queries) if q.strip()]
    return [str(q).strip() for q in part_queries if str(q).strip()]


def check_build_compatibility(part_queries: Sequence[str] | str) -> dict[str, Any]:
    """Deterministically check compatibility across two or more PC components."""
    queries = _normalize_part_queries(part_queries)
    resolved: list[Product] = []
    not_found: list[str] = []
    seen_ids: set[str] = set()

    for q in queries:
        prod = _find_product(q)
        if prod is None:
            not_found.append(q)
        elif prod.id not in seen_ids:
            seen_ids.add(prod.id)
            resolved.append(prod)

    by_cat: dict[str, Product] = {}
    duplicate_categories: list[str] = []
    for prod in resolved:
        if prod.kategori in by_cat:
            duplicate_categories.append(prod.kategori)
        else:
            by_cat[prod.kategori] = prod

    checks: list[dict[str, str]] = []
    cpu = by_cat.get("CPU")
    mb = by_cat.get("Hovedkort")
    ram = by_cat.get("RAM")
    gpu = by_cat.get("GPU")
    psu = by_cat.get("PSU")
    case = by_cat.get("Kabinett")
    cooler = by_cat.get("Kjøler")
    ssd = by_cat.get("SSD")

    if cpu and mb:
        checks.extend(_check_cpu_and_motherboard(cpu, mb))
    if ram and mb:
        checks.extend(_check_ram_and_board(ram, mb))
    if ram and cpu:
        checks.extend(_check_ram_and_cpu(ram, cpu))
    if cooler and (cpu or mb):
        checks.extend(_check_cooler_and_socket_target(cooler, cpu or mb))
    if mb and case:
        checks.extend(_check_motherboard_and_case(mb, case))
    if gpu and case:
        checks.extend(_check_dimension_limit(gpu, "length_mm", case, "case_max_gpu_mm", "GPU-lengde (GPU / Kabinett)"))
    if cooler and case:
        checks.extend(_check_dimension_limit(cooler, "cooler_height_mm", case, "case_max_cooler_mm", "Kjølerhøyde (Kjøler / Kabinett)"))
    if psu and (gpu or cpu):
        checks.extend(_check_psu_against_parts(psu, gpu, cpu))
    if ssd and mb:
        checks.extend(_check_ssd_and_board(ssd, mb))

    fail_count = sum(1 for c in checks if c["status"] == "FAIL")
    unverified_items = [c["message"] for c in checks if c["status"] == "UNVERIFIED"]

    if not_found or fail_count > 0 or len(resolved) < 2:
        status: Literal["COMPATIBLE", "UNVERIFIED", "INCOMPATIBLE"] = "INCOMPATIBLE"
    elif unverified_items or not checks:
        status = "UNVERIFIED"
    else:
        status = "COMPATIBLE"

    total_price = sum(p.pris for p in resolved) if resolved else None
    return {
        "compatible": status == "COMPATIBLE",
        "status": status,
        "fully_verified": status == "COMPATIBLE",
        "total_price": total_price,
        "parts": [p.model_dump() for p in resolved],
        "not_found": not_found,
        "duplicate_categories": duplicate_categories,
        "checks": checks,
        "unverified_reasons": unverified_items,
    }
