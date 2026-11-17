import re
from typing import Any, Literal, Optional, Sequence
from pydantic import BaseModel
from multicom_agent.db.products import Product, get_all_products

CheckStatus = Literal["PASS", "FAIL", "UNVERIFIED"]

# Display label per check status, shared by the Specialist report and the UI.
CHECK_STATUS_LABEL: dict[str, str] = {"PASS": "OK", "FAIL": "FEIL", "UNVERIFIED": "IKKE VERIFISERT"}

# Rule names that other modules react to.
RULE_SOCKET = "Sokkel (CPU / Hovedkort)"

# Assumed draw of everything except CPU and GPU (motherboard, RAM, drives, fans),
# used when a build has no GPU and the PSU can only be compared with the CPU.
SYSTEM_BASE_POWER_W = 150


def _norm_socket(text: str) -> str:
    return re.sub(r"\s+", "", text or "").upper()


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

    # 2. Name match: every query token appears in the name, shortest name first
    matches = _name_matches(cleaned, products)
    return matches[0] if matches else None


def _name_matches(query: str, products: list[Product]) -> list[Product]:
    """Products whose name contains every token of the query, shortest name first.

    Falls back to a plain substring search when no product matches token by token.
    """
    query_tokens = _normalize_tokens(query)
    matches: list[Product] = []
    for p in products:
        name_tokens = set(_normalize_tokens(p.navn))
        if all(t in name_tokens or any(t in nt for nt in name_tokens) for t in query_tokens):
            matches.append(p)
    if not matches:
        lower_query = query.lower()
        matches = [p for p in products if lower_query in p.navn.lower()]
    return sorted(matches, key=lambda p: len(p.navn))


def _without_unknown_words(query: str, products: list[Product]) -> str:
    """Remove digit-free words that occur in no product name (e.g. "kortet", "den")."""
    known: set[str] = set()
    for p in products:
        known.update(_normalize_tokens(p.navn))
    kept = [
        t for t in _normalize_tokens(query)
        if any(ch.isdigit() for ch in t) or t in known or any(t in k for k in known)
    ]
    return " ".join(kept)


def _resolve_build_part(query: str) -> tuple[Optional[Product], list[Product]]:
    """Resolve one part for build validation without guessing.

    Returns (product, []) for an exact ID, an exact name or a name that fits only one product,
    (None, candidates) when the name fits several products, and (None, []) when nothing fits.
    """
    cleaned = query.strip()
    products = get_all_products()
    lower = cleaned.lower()
    for p in products:
        if p.id.lower() == lower or p.navn.lower() == lower:
            return p, []
    matches = _name_matches(cleaned, products)
    if not matches:
        # Customers and the Dialog-agent add everyday words ("det ASUS TUF B650-kortet").
        # Drop words that appear in no product name at all, but never a word with a digit:
        # a model code like "14700KS" that is not in the catalogue must stay "not found".
        cleaned = _without_unknown_words(cleaned, products)
        matches = _name_matches(cleaned, products) if cleaned else []
    if len(matches) == 1:
        return matches[0], []
    # Several hits: a name containing every query word as a whole word wins, so
    # "i7-14700K" picks the 14700K and not also the 14700KF.
    query_tokens = set(_normalize_tokens(cleaned))
    whole_word = [p for p in matches if query_tokens <= set(_normalize_tokens(p.navn))]
    if len(whole_word) == 1:
        return whole_word[0], []
    return None, matches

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

    if category:
        products = [p for p in products if p.kategori.lower() == category.lower()]
    if max_price:
        products = [p for p in products if p.pris <= max_price]
    if socket:
        products = [p for p in products if _norm_socket(p.socket_type) == _norm_socket(socket)]
    if in_stock_only:
        # Unknown stock is not "in stock": only keep products the data says are available.
        products = [p for p in products if p.spesifikasjoner.get("lagerstatus") == "På lager"]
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
    status: CheckStatus,
    message: str,
) -> dict[str, str]:
    return {"pair": pair, "rule": rule, "status": status, "message": message}


def _missing(*fields: tuple[Product, str, Any]) -> list[str]:
    """List "<product> mangler <field>" for every (product, field, value) whose value is empty."""
    return [f"{prod.navn} mangler {field}" for prod, field, value in fields if value is None or value in ("", [])]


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
        missing = _missing((cpu, "socket_type", cpu_sock), (mb, "socket_type", mb_sock))
        checks.append(_unverified_missing(pair, RULE_SOCKET, missing))
    elif cpu_sock == mb_sock:
        checks.append(_check_item(pair, RULE_SOCKET, "PASS", f"Begge bruker sokkel {cpu.socket_type}."))
    else:
        checks.append(_check_item(pair, RULE_SOCKET, "FAIL", f"Ulik sokkel: CPU har {cpu.socket_type}, hovedkort har {mb.socket_type}."))
    return checks


def _check_ram_and_board(ram: Product, mb: Product) -> list[dict[str, str]]:
    checks: list[dict[str, str]] = []
    pair = f"{ram.navn} + {mb.navn}"
    ram_types = _parse_memory_types(ram)
    mb_types = _parse_memory_types(mb)
    if not ram_types or not mb_types:
        missing = _missing((ram, "minnetype", ram_types), (mb, "minnetype", mb_types))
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
        missing = _missing((ram, "ram_modules", ram_mods), (mb, "ram_slots", mb_slots))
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
        missing = _missing((ram, "minnetype", ram_types), (cpu, "minnetype", cpu_types))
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
        missing = _missing((cooler, "socket_type", cooler_socks), (target, "socket_type", target_sock))
        return [_unverified_missing(pair, f"Kjølersokkel ({target.kategori})", missing)]
    if target_sock in cooler_socks:
        return [_check_item(pair, f"Kjølersokkel ({target.kategori})", "PASS", f"Kjøleren passer sokkel {target.socket_type}.")]
    return [_check_item(pair, f"Kjølersokkel ({target.kategori})", "FAIL", f"Kjøleren passer {cooler.socket_type}, ikke {target.socket_type}.")]


def _check_motherboard_and_case(mb: Product, case: Product) -> list[dict[str, str]]:
    pair = f"{mb.navn} + {case.navn}"
    mb_ffs = _parse_form_factors(str(mb.spesifikasjoner.get("form_factor", "")))
    case_ffs = _parse_form_factors(str(case.spesifikasjoner.get("form_factor", "")))
    if not mb_ffs or not case_ffs:
        missing = _missing((mb, "form_factor", mb_ffs), (case, "form_factor", case_ffs))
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
        missing = _missing((part, part_key, part_mm), (case, case_key, case_mm))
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
            missing = _missing((psu, "watt", psu_w), (gpu, "min_psu_w", min_psu))
            checks.append(_unverified_missing(pair, "Strømforsyning (PSU / GPU)", missing))
        elif psu_w >= min_psu:
            checks.append(_check_item(pair, "Strømforsyning (PSU / GPU)", "PASS", f"{int(psu_w)} W oppfyller GPU-ens minimumskrav på {int(min_psu)} W."))
        else:
            checks.append(_check_item(pair, "Strømforsyning (PSU / GPU)", "FAIL", f"For svak strømforsyning: {int(psu_w)} W er under GPU-ens minimumskrav på {int(min_psu)} W."))
    elif cpu is not None:
        pair = f"{psu.navn} + {cpu.navn}"
        cpu_w = _spec_number(cpu, "cpu_power_w")
        if psu_w is None or cpu_w is None:
            missing = _missing((psu, "watt", psu_w), (cpu, "cpu_power_w", cpu_w))
            checks.append(_unverified_missing(pair, "Strømforsyning (PSU / CPU)", missing))
        else:
            needed_w = cpu_w + SYSTEM_BASE_POWER_W
            basis = (
                f"prosessorens {int(cpu_w)} W pluss anslagsvis {SYSTEM_BASE_POWER_W} W for resten av "
                f"maskinen (hovedkort, minne, lagring, vifter) = {int(needed_w)} W. Skjermkort er ikke tatt med"
            )
            if psu_w >= needed_w:
                checks.append(_check_item(pair, "Strømforsyning (PSU / CPU)", "PASS", f"{int(psu_w)} W dekker {basis}."))
            else:
                checks.append(_check_item(pair, "Strømforsyning (PSU / CPU)", "FAIL", f"{int(psu_w)} W er for lite: behovet er {basis}."))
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
    ambiguous: dict[str, list[str]] = {}
    seen_ids: set[str] = set()

    for q in queries:
        prod, candidates = _resolve_build_part(q)
        if candidates:
            # Several products match: never pick one silently, ask the customer which one they mean.
            ambiguous[q] = [f"{c.navn} ({c.id})" for c in candidates[:5]]
        elif prod is None:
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

    status: Literal["COMPATIBLE", "UNVERIFIED", "INCOMPATIBLE"]
    if not_found or fail_count > 0 or (len(resolved) < 2 and not ambiguous):
        status = "INCOMPATIBLE"
    elif unverified_items or ambiguous or not checks:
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
        "ambiguous": ambiguous,
        "duplicate_categories": duplicate_categories,
        "checks": checks,
        "unverified_reasons": unverified_items,
    }
