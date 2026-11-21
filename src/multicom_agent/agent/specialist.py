from typing import Any, Optional, Sequence
from multicom_agent.tools.compatibility import (
    CHECK_STATUS_LABEL,
    RULE_SOCKET,
    check_build_compatibility,
    find_products,
    search_products,
)


def _format_product_specs(specs: dict[str, Any]) -> str:
    """Format relevant compatibility fields concisely for the Dialog-agent."""
    parts: list[str] = []
    if specs.get("socket_type"):
        parts.append(f"Sokkel: {specs['socket_type']}")
    if specs.get("minnetype"):
        parts.append(f"Minne: {specs['minnetype']}")
    if specs.get("ram_gb") and specs.get("ram_modules"):
        parts.append(f"{specs['ram_gb']} GB ({specs['ram_modules']}x)")
    elif specs.get("ram_slots"):
        parts.append(f"Minnespor: {specs['ram_slots']}")
    if specs.get("form_factor"):
        parts.append(f"Formfaktor: {specs['form_factor']}")
    if specs.get("length_mm"):
        parts.append(f"Lengde: {specs['length_mm']} mm")
    if specs.get("case_max_gpu_mm"):
        parts.append(f"Maks GPU: {specs['case_max_gpu_mm']} mm")
    if specs.get("cooler_height_mm"):
        parts.append(f"Høyde: {specs['cooler_height_mm']} mm")
    if specs.get("case_max_cooler_mm"):
        parts.append(f"Maks kjøler: {specs['case_max_cooler_mm']} mm")
    if specs.get("watt"):
        parts.append(f"Effekt: {specs['watt']} W")
    elif specs.get("cpu_power_w"):
        parts.append(f"TDP: {specs['cpu_power_w']} W")
    if specs.get("min_psu_w"):
        parts.append(f"Min. PSU: {specs['min_psu_w']} W")
    if specs.get("m2_slots"):
        parts.append(f"M.2-spor: {specs['m2_slots']}")
    if specs.get("interface"):
        parts.append(f"Grensesnitt: {specs['interface']}")
    return " | ".join(parts) if parts else "Ingen tekniske mål oppgitt"


# Products shown to the Dialog-agent per search. Enough to choose from, small enough for a local model.
SEARCH_RESULTS_SHOWN = 8


def _as_price(value: Any) -> Optional[int]:
    """A price the model sent as int, float or text ("3000"), or None if it is missing or not a number."""
    try:
        return int(float(value)) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def specialist_search(
    category: Optional[str] = None,
    max_price: Optional[Any] = None,
    socket: Optional[str] = None,
    in_stock_only: Any = False,
    query: Optional[str] = None,
    min_price: Optional[Any] = None,
    **_ignored: Any,
) -> str:
    """Run a deterministic catalogue search and format the hits for the Dialog-agent."""
    price_limit = _as_price(max_price)
    stock_only = str(in_stock_only).lower() in ("true", "1", "yes", "ja")

    filters = dict(
        category=category or None,
        max_price=price_limit,
        min_price=_as_price(min_price),
        socket=socket or None,
        in_stock_only=stock_only,
        limit=None,
    )
    hits = find_products(**filters, query=query or None)
    # Said with every miss: small models otherwise guess why a product is missing ("ikke lansert ennå").
    no_guessing = "Si til kunden at det ikke finnes i produktutvalget, uten å gjette hvorfor."
    note = ""
    if not hits and query:
        # Models often put a use case ("gaming") in query; retry without the name filter
        hits = find_products(**filters)
        if hits:
            note = (f" Ingen produktnavn inneholdt '{query}', så søket viser alle treff uten navnefilter. "
                    f"Hvis '{query}' er et bestemt produkt kunden spurte etter, finnes det ikke i produktutvalget. "
                    f"{no_guessing}")
    if not hits:
        return f"SØKERESULTAT: Ingen produkter funnet med disse kriteriene. {no_guessing}"

    shown = hits[:SEARCH_RESULTS_SHOWN]
    order = "dyreste innenfor budsjettet først" if price_limit else "billigste først"
    lines = [
        f"SØKERESULTAT: viser {len(shown)} av {len(hits)} treff ({order}). "
        f"Anbefal kun fra denne listen.{note}"
    ]
    for p in shown:
        specs = p["spesifikasjoner"]
        spec_summary = _format_product_specs(specs)
        line = (
            f"- {p['navn']} | {p['kategori']} | {spec_summary} | "
            f"{p['pris']} kr | {specs.get('lagerstatus', 'ukjent lagerstatus')} | Varenr: {p['id']}"
        )
        # Fields the scraper could not find. The Dialog-agent must say these are unverified, never guess.
        if specs.get("mangler"):
            line += f" | IKKE VERIFISERT (data mangler): {', '.join(specs['mangler'])}"
        lines.append(line)
    return "\n".join(lines)

def specialist_validate_build(part_queries: Sequence[str] | str) -> dict[str, Any]:
    """Validate compatibility across multiple PC components and return a structured report."""
    result = check_build_compatibility(part_queries)
    status = result["status"]
    parts = result["parts"]
    checks = result["checks"]
    not_found = result["not_found"]
    total_price = result["total_price"]

    header_map = {
        "COMPATIBLE": "VALIDATION RESULT: TRUE\nStatus: Alle kontrollerte komponenter er kompatible.",
        "UNVERIFIED": "VALIDATION RESULT: UNVERIFIED\nStatus: Ingen feil funnet, men enkelte spesifikasjoner eller produktvalg kunne ikke bekreftes.",
        "INCOMPATIBLE": "VALIDATION RESULT: FALSE\nStatus: Inkompatible komponenter eller manglende produkt.",
    }
    lines = [header_map[status]]

    if parts:
        lines.append("Komponenter:")
        for p in parts:
            lines.append(f"- [{p['kategori']}] {p['navn']} ({p['pris']} kr, Varenr: {p['id']})")
        # No total for a combination that does not work: the model would quote it as a price to pay.
        if total_price is not None and status != "INCOMPATIBLE":
            lines.append(f"Totalpris: {total_price} kr inkl. mva.")

    if not_found:
        lines.append(f"Ikke funnet i produktutvalget: {', '.join(not_found)}")

    for query, candidates in result["ambiguous"].items():
        lines.append(
            f"Flertydig: '{query}' passer med flere produkter ({'; '.join(candidates)}). "
            "Spør kunden hvilket produkt som menes, og valider på nytt med varenummeret."
        )

    if result["duplicate_categories"]:
        lines.append(f"Merk: Flere produkter fra samme kategori ({', '.join(result['duplicate_categories'])}).")

    if checks:
        lines.append("Kontrollpunkter:")
        for c in checks:
            lines.append(f"- [{CHECK_STATUS_LABEL[c['status']]}] {c['rule']}: {c['message']}")
    elif not not_found and not result["ambiguous"] and len(parts) >= 2:
        lines.append("Ingen direkte kompatibilitetsregler gjelder mellom disse kategoriene.")

    # Suggest a compatible motherboard if CPU and motherboard sockets failed
    suggested_alternative: Optional[dict[str, Any]] = None
    cpu_part = next((p for p in parts if p["kategori"] == "CPU"), None)
    socket_fail = any(c["status"] == "FAIL" and c["rule"] == RULE_SOCKET for c in checks)
    if socket_fail and cpu_part:
        req_socket = cpu_part["spesifikasjoner"].get("socket_type", "")
        if req_socket:
            mb_alternatives = search_products(req_socket, category="Hovedkort")
            if mb_alternatives:
                suggested_alternative = mb_alternatives[0]
                lines.append(
                    f"Anbefalt kompatibelt hovedkort for {cpu_part['navn']} ({req_socket}): "
                    f"{suggested_alternative['navn']} (Varenr: {suggested_alternative['id']}, Pris: {suggested_alternative['pris']} kr)."
                )
                # Give the total for the suggested pair, so the Dialog-agent never has to add prices itself.
                lines.append(
                    f"Totalpris for {cpu_part['navn']} + {suggested_alternative['navn']}: "
                    f"{cpu_part['pris'] + suggested_alternative['pris']} kr inkl. mva."
                )

    return {
        "kind": "build",
        "compatible": result["compatible"],
        "status": status,
        "fully_verified": result["fully_verified"],
        "total_price": total_price,
        "parts": parts,
        "checks": checks,
        "unverified_reasons": result["unverified_reasons"],
        "not_found": not_found,
        "ambiguous": result["ambiguous"],
        "suggested_alternative": suggested_alternative,
        "report": "\n".join(lines),
    }
