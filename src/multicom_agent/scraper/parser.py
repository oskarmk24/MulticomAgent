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

MEMORY_REGEXES = [
    (r"\b(ddr5)\b", "DDR5"),
    (r"\b(ddr4)\b", "DDR4"),
    (r"\b(ddr3)\b", "DDR3"),
]

# Each desktop chipset belongs to exactly one socket-type (fixed hardware fact).
CHIPSET_SOCKETS: dict[str, str] = {
    # AMD AM5
    "a620": "AM5", "b650": "AM5", "b650e": "AM5", "x670": "AM5", "x670e": "AM5",
    "b840": "AM5", "b850": "AM5", "x870": "AM5", "x870e": "AM5",
    # AMD AM4
    "a320": "AM4", "a520": "AM4", "b350": "AM4", "b450": "AM4", "b550": "AM4",
    "x370": "AM4", "x470": "AM4", "x570": "AM4",
    # Intel LGA 1851
    "h810": "LGA 1851", "b860": "LGA 1851", "z890": "LGA 1851",
    # Intel LGA 1700
    "h610": "LGA 1700", "b660": "LGA 1700", "h670": "LGA 1700", "z690": "LGA 1700",
    "b760": "LGA 1700", "h770": "LGA 1700", "z790": "LGA 1700",
}

def extract_chipset_from_text(text: str) -> Optional[str]:
    """Find a known desktop chipset name (e.g. 'B650', 'Z790') in text."""
    lower = text.lower()
    # Longest names first so 'x670e' wins over 'x670'
    for chipset in sorted(CHIPSET_SOCKETS, key=len, reverse=True):
        if re.search(rf"(?<![a-z0-9]){chipset}(?![0-9])", lower):
            return chipset.upper()
    return None

def socket_from_chipset(chipset: Optional[str]) -> Optional[str]:
    """Look up the socket-type for a chipset, or None if unknown."""
    if not chipset:
        return None
    return CHIPSET_SOCKETS.get(chipset.lower())

def extract_socket_from_text(text: str) -> Optional[str]:
    """Extract and normalize CPU/Motherboard socket-type from text."""
    lower = text.lower()
    for pattern, normalized in SOCKET_REGEXES:
        found_match = re.search(pattern, lower)
        if found_match:
            if callable(normalized):
                return normalized(found_match)
            return normalized
    return None

def extract_memory_type_from_text(text: str) -> Optional[str]:
    """Extract memory standard (DDR4, DDR5) from text."""
    lower = text.lower()
    for pattern, normalized in MEMORY_REGEXES:
        found_match = re.search(pattern, lower)
        if found_match:
            return normalized
    return None

def extract_wattage_from_text(text: str) -> Optional[int]:
    """Extract PSU wattage from text (e.g. '750W' or '850 W')."""
    found_wattage = re.search(r"\b(\d{3,4})\s*w\b", text.lower())
    if found_wattage:
        return int(found_wattage.group(1))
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

    valid_categories = ("CPU", "Hovedkort", "RAM", "GPU", "PSU")
    if not prod_id or not navn or kategori not in valid_categories or not url:
        return None

    # Determine price
    if "pris" in raw and isinstance(raw["pris"], int):
        pris = raw["pris"]
    else:
        pris = parse_price_string(str(raw.get("pris_raw", "")))

    if pris <= 0:
        return None

    # Determine specifications
    specs = raw.get("spesifikasjoner", {})
    if not isinstance(specs, dict):
        specs = {}

    full_text = f"{navn} {raw.get('spesifikasjoner_raw', '')}"

    if kategori in ("CPU", "Hovedkort"):
        socket = specs.get("socket_type") or extract_socket_from_text(full_text)
        if not socket:
            return None
        specs["socket_type"] = socket

        # Check for optional memory type on motherboards
        mem_type = specs.get("minnetype") or extract_memory_type_from_text(full_text)
        if mem_type:
            specs["minnetype"] = mem_type

    elif kategori == "RAM":
        mem_type = specs.get("minnetype") or extract_memory_type_from_text(full_text)
        if mem_type:
            specs["minnetype"] = mem_type

    elif kategori == "PSU":
        watt = specs.get("watt") or extract_wattage_from_text(full_text)
        if watt:
            specs["watt"] = int(watt)

    return Product(
        id=prod_id,
        navn=navn,
        kategori=kategori,
        pris=pris,
        spesifikasjoner=specs,
        url=url,
    )
