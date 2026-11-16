from typing import Any, Optional
from multicom_agent.tools.compatibility import check_compatibility, find_products, search_products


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
        line = (
            f"- {p['navn']} | {p['kategori']} | Sokkel: {specs.get('socket_type', '?')} | "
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
