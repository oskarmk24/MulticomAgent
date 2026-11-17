from typing import Any, Optional, Sequence
from multicom_agent.tools.compatibility import (
    CHECK_STATUS_LABEL,
    RULE_SOCKET,
    check_build_compatibility,
    check_compatibility,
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


def specialist_search(
    category: Optional[str] = None,
    max_price: Optional[Any] = None,
    socket: Optional[str] = None,
    in_stock_only: Any = False,
    query: Optional[str] = None,
    **_ignored: Any,
) -> str:
    """Run a deterministic catalogue search and format the hits for the Dialog-agent."""
    try:
        price_limit = int(float(max_price)) if max_price not in (None, "") else None
    except (TypeError, ValueError):
        price_limit = None
    stock_only = str(in_stock_only).lower() in ("true", "1", "yes", "ja")

    filters = dict(
        category=category or None,
        max_price=price_limit,
        socket=socket or None,
        in_stock_only=stock_only,
    )
    hits = find_products(**filters, query=query or None)
    note = ""
    if not hits and query:
        # Models often put a use case ("gaming") in query; retry without the name filter
        hits = find_products(**filters)
        if hits:
            note = f" Ingen produktnavn inneholdt '{query}', så søket viser alle treff uten navnefilter."
    if not hits:
        return "SØKERESULTAT: Ingen produkter funnet med disse kriteriene."

    lines = [f"SØKERESULTAT: {len(hits)} produkter (billigste først). Anbefal kun fra denne listen.{note}"]
    for p in hits:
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

SPECIALIST_SYSTEM_PROMPT = """Du er en streng teknisk validator for Multicom. 
Du mottar henvendelser fra Dialog-agenten. 
Du snakker ALDRI direkte med kunden. 
Bruk verktøyene dine til å slå opp i produktdatabasen (JSON) og sjekke om 'socket_type' på CPU og Hovedkort er identiske. 
Returner kun teknisk validering: TRUE eller FALSE, sammen med teknisk begrunnelse og eventuelle alternative komponenter til Dialog-agenten."""

def specialist_validate(cpu_query: str, motherboard_query: str) -> dict[str, Any]:
    """Execute hardware compatibility validation and return a structured report."""
    comp_result = check_compatibility(cpu_query, motherboard_query)

    is_compatible = comp_result.get("compatible", False)
    socket_type = comp_result.get("socket_type")
    total_price = comp_result.get("total_price")
    cpu_name = comp_result.get("cpu_name") or cpu_query
    mb_name = comp_result.get("motherboard_name") or motherboard_query
    
    suggested_alternative: Optional[dict[str, Any]] = None

    if is_compatible:
        report = (
            f"VALIDATION RESULT: TRUE\n"
            f"Status: Kompatible.\n"
            f"Prosessor: {cpu_name}\n"
            f"Hovedkort: {mb_name}\n"
            f"Felles sokkel: {socket_type}\n"
            f"Totalpris: {total_price} kr inkl. mva."
        )
    else:
        # If incompatible and CPU socket was resolved, find matching motherboard
        req_socket = comp_result.get("cpu_socket")
        if req_socket:
            mb_matches = search_products(req_socket, category="Hovedkort")
            if mb_matches:
                suggested_alternative = mb_matches[0]

        alt_text = ""
        if suggested_alternative:
            alt_text = (
                f"\nAnbefalt kompatibelt alternativ for {cpu_name} ({req_socket}): "
                f"{suggested_alternative['navn']} (Varenr: {suggested_alternative['id']}, Pris: {suggested_alternative['pris']} kr)."
            )

        report = (
            f"VALIDATION RESULT: FALSE\n"
            f"Status: Inkompatible.\n"
            f"Begrunnelse: {comp_result.get('reason')}"
            f"{alt_text}"
        )

    return {
        "compatible": is_compatible,
        "cpu_name": cpu_name,
        "motherboard_name": mb_name,
        "socket_type": socket_type,
        "total_price": total_price,
        "suggested_alternative": suggested_alternative,
        "report": report,
    }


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
        if total_price is not None:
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
