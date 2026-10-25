from typing import Any, Optional
from multicom_agent.tools.compatibility import check_compatibility, get_product_info, search_products

SPECIALIST_SYSTEM_PROMPT = """Du er en streng teknisk validator for Multicom. 
Du mottar henvendelser fra Dialog-agenten. 
Du snakker ALDRI direkte med kunden. 
Bruk verktøyene dine til å slå opp i produktdatabasen (JSON) og sjekke om 'socket_type' på CPU og Hovedkort er identiske. 
Returner kun teknisk validering: TRUE eller FALSE, sammen med teknisk begrunnelse og eventuelle alternative komponenter til Dialog-agenten."""

def specialist_validate(cpu_query: str, motherboard_query: str) -> dict[str, Any]:
    """Execute hardware compatibility validation and return a structured report."""
    comp_result = check_compatibility(cpu_query, motherboard_query)
    
    cpu_info = get_product_info(cpu_query)
    mb_info = get_product_info(motherboard_query)

    is_compatible = comp_result.get("compatible", False)
    socket_type = comp_result.get("socket_type")
    total_price = comp_result.get("total_price")
    cpu_name = comp_result.get("cpu_name") or (cpu_info["navn"] if cpu_info else cpu_query)
    mb_name = comp_result.get("motherboard_name") or (mb_info["navn"] if mb_info else motherboard_query)
    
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
        # If incompatible and we have CPU socket, find matching motherboard
        if cpu_info and cpu_info.get("spesifikasjoner", {}).get("socket_type"):
            req_socket = cpu_info["spesifikasjoner"]["socket_type"]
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
