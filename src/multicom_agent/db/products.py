import json
import os
from pathlib import Path
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field

ROOT_DIR = Path(__file__).resolve().parent.parent.parent.parent
DEFAULT_DATA_PATH = ROOT_DIR / "produkter.json"


def configured_data_path() -> Path:
    """Product data file: PRODUKTDATA_PATH from the environment, else produkter.json."""
    configured = os.getenv("PRODUKTDATA_PATH")
    if not configured:
        return DEFAULT_DATA_PATH
    path = Path(configured)
    return path if path.is_absolute() else ROOT_DIR / path

Kategori = Literal["CPU", "Hovedkort", "RAM", "GPU", "PSU", "Kabinett", "Kjøler", "SSD", "HDD"]
ALLE_KATEGORIER: tuple[str, ...] = Kategori.__args__


class Product(BaseModel):
    id: str
    navn: str
    kategori: Kategori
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
    data_path = path or configured_data_path()
    if not data_path.exists():
        hint = ""
        if data_path != DEFAULT_DATA_PATH:
            hint = (
                " This file is generated locally and not stored in git. Create it with: "
                "cd tools/multicom_scraper && python scraper.py && python export_produkter.py "
                "(or unset PRODUKTDATA_PATH to use produkter.json)."
            )
        raise FileNotFoundError(f"Product data file not found at {data_path}.{hint}")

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
