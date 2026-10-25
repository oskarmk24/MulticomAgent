import re
from typing import Any, Optional
from multicom_agent.db.products import Product

SOCKET_REGEXES = [
    (r"\b(am5)\b", "AM5"),
    (r"\b(am4)\b", "AM4"),
    (r"\b(lga\s*1700)\b", "LGA 1700"),
    (r"\b(lga\s*1851)\b", "LGA 1851"),
    (r"\b(lga\s*1200)\b", "LGA 1200"),
    (r"\b(str5|tr4|swrx8)\b", lambda m: m.group(1).upper()),
]

def extract_socket_from_text(text: str) -> Optional[str]:
    """Extract and normalize CPU/Motherboard socket type from text."""
    lower = text.lower()
    for pattern, normalized in SOCKET_REGEXES:
        found_match = re.search(pattern, lower)
        if found_match:
            if callable(normalized):
                return normalized(found_match)
            return normalized
    return None

def parse_price_string(price_str: str) -> int:
    """Parse Norwegian currency strings (e.g. '2 790,-' or 'kr 4 990,00') into integer."""
    if not price_str:
        return 0
    # Remove everything after comma or hyphen
    cleaned = re.split(r"[,–-]", price_str)[0]
    # Keep only digits
    digits = re.sub(r"[^\d]", "", cleaned)
    return int(digits) if digits else 0

def normalize_product_record(raw: dict[str, Any]) -> Optional[Product]:
    """Transform raw scraped fields into a valid Product domain model."""
    prod_id = str(raw.get("id", "")).strip()
    navn = str(raw.get("navn", "")).strip()
    kategori = raw.get("kategori")
    url = str(raw.get("url", "")).strip()

    if not prod_id or not navn or kategori not in ("CPU", "Hovedkort") or not url:
        return None

    # Determine price
    if "pris" in raw and isinstance(raw["pris"], int):
        pris = raw["pris"]
    else:
        pris = parse_price_string(str(raw.get("pris_raw", "")))

    if pris <= 0:
        return None

    # Determine specifications and socket
    specs = raw.get("spesifikasjoner", {})
    if not isinstance(specs, dict):
        specs = {}

    socket = specs.get("socket_type") or extract_socket_from_text(navn) or extract_socket_from_text(str(raw.get("spesifikasjoner_raw", "")))

    if not socket:
        return None

    specs["socket_type"] = socket

    return Product(
        id=prod_id,
        navn=navn,
        kategori=kategori,
        pris=pris,
        spesifikasjoner=specs,
        url=url,
    )
