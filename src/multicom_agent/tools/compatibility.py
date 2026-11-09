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
