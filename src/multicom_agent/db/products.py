import json
from pathlib import Path
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field

DEFAULT_DATA_PATH = Path(__file__).resolve().parent.parent.parent.parent / "produkter.json"

class Product(BaseModel):
    id: str
    navn: str
    kategori: Literal["CPU", "Hovedkort", "RAM", "GPU", "PSU"]
    pris: int
    spesifikasjoner: dict[str, Any]
    url: str

    @property
    def socket_type(self) -> str:
        return str(self.spesifikasjoner.get("socket_type", "")).strip()

    @property
    def minnetype(self) -> str:
        return str(self.spesifikasjoner.get("minnetype", "")).strip()

    @property
    def watt(self) -> Optional[int]:
        val = self.spesifikasjoner.get("watt")
        return int(val) if val is not None else None


_CACHED_PRODUCTS: Optional[list[Product]] = None

def load_products(path: Optional[Path] = None) -> list[Product]:
    """Load and validate products from JSON file."""
    data_path = path or DEFAULT_DATA_PATH
    if not data_path.exists():
        raise FileNotFoundError(f"Product data file not found at {data_path}")

    with open(data_path, "r", encoding="utf-8") as f:
        raw_items = json.load(f)

    return [Product(**item) for item in raw_items]


def get_all_products(path: Optional[Path] = None) -> list[Product]:
    """Retrieve all products using in-memory cache."""
    global _CACHED_PRODUCTS
    if _CACHED_PRODUCTS is None or path is not None:
        loaded = load_products(path)
        if path is None:
            _CACHED_PRODUCTS = loaded
        return loaded
    return _CACHED_PRODUCTS


def clear_product_cache() -> None:
    """Clear product cache for test isolation."""
    global _CACHED_PRODUCTS
    _CACHED_PRODUCTS = None
