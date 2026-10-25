import re
from typing import Any, Optional
from pydantic import BaseModel
from multicom_agent.db.products import Product, get_all_products

class CompatibilityResult(BaseModel):
    compatible: bool
    reason: str
    cpu_name: Optional[str] = None
    motherboard_name: Optional[str] = None
    socket_type: Optional[str] = None
    total_price: Optional[int] = None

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

def check_compatibility(cpu_id: str, motherboard_id: str) -> dict[str, Any]:
    """Deterministically check socket compatibility between a CPU and a motherboard."""
    # Lookup products by ID or name
    cpu = _find_product(cpu_id, category="CPU") or _find_product(cpu_id)
    if cpu is None:
        return CompatibilityResult(
            compatible=False,
            reason=f"Fant ikke prosessor (CPU) med ID eller søketreff '{cpu_id}'. Ugyldig referanse.",
        ).model_dump()

    if cpu.kategori != "CPU":
        return CompatibilityResult(
            compatible=False,
            reason=f"Produktet '{cpu.navn}' ({cpu.id}) er registrert som {cpu.kategori}, ikke CPU.",
        ).model_dump()

    motherboard = _find_product(motherboard_id, category="Hovedkort") or _find_product(motherboard_id)
    if motherboard is None:
        return CompatibilityResult(
            compatible=False,
            reason=f"Fant ikke hovedkort med ID eller søketreff '{motherboard_id}'. Ugyldig referanse.",
        ).model_dump()

    if motherboard.kategori != "Hovedkort":
        return CompatibilityResult(
            compatible=False,
            reason=f"Produktet '{motherboard.navn}' ({motherboard.id}) er registrert som {motherboard.kategori}, ikke Hovedkort.",
        ).model_dump()

    cpu_socket = cpu.socket_type.strip().upper()
    mb_socket = motherboard.socket_type.strip().upper()

    if not cpu_socket or not mb_socket:
        return CompatibilityResult(
            compatible=False,
            cpu_name=cpu.navn,
            motherboard_name=motherboard.navn,
            reason="Mangler socket-informasjon på en eller begge komponenter for å kunne avgjøre kompatibilitet.",
        ).model_dump()

    if cpu_socket == mb_socket:
        return CompatibilityResult(
            compatible=True,
            cpu_name=cpu.navn,
            motherboard_name=motherboard.navn,
            socket_type=cpu_socket,
            total_price=cpu.pris + motherboard.pris,
            reason=f"Kompatible! Både {cpu.navn} og {motherboard.navn} benytter socket {cpu_socket}.",
        ).model_dump()
    else:
        return CompatibilityResult(
            compatible=False,
            cpu_name=cpu.navn,
            motherboard_name=motherboard.navn,
            socket_type=None,
            total_price=None,
            reason=f"Inkompatible: {cpu.navn} bruker socket {cpu_socket}, mens {motherboard.navn} har socket {mb_socket}. De fysiske soklene passer ikke sammen.",
        ).model_dump()
