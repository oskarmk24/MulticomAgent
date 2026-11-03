from pathlib import Path
import json
import pytest

PRODUCTS_FILE = Path(__file__).resolve().parent.parent / "produkter.json"

REQUIRED_FIELDS = {"id", "navn", "kategori", "pris", "spesifikasjoner", "url"}
VALID_CATEGORIES = {"CPU", "Hovedkort", "RAM", "GPU", "PSU"}
VALID_SOCKETS = {"AM5", "AM4", "LGA 1700", "LGA 1851"}

def test_products_file_exists():
    assert PRODUCTS_FILE.exists(), f"{PRODUCTS_FILE} does not exist"

def test_products_file_has_valid_json_structure():
    with open(PRODUCTS_FILE, "r", encoding="utf-8") as f:
        products = json.load(f)

    assert isinstance(products, list), "produkter.json must contain a list of products"
    assert len(products) >= 15, f"Expected at least 15 products, found {len(products)}"

    categories_found = set()
    sockets_found = set()
    seen_ids = set()

    for idx, p in enumerate(products):
        assert isinstance(p, dict), f"Item {idx} is not a dictionary"
        
        # Check required fields
        for field in REQUIRED_FIELDS:
            assert field in p, f"Item {p.get('id', idx)} is missing required field '{field}'"
        
        # ID uniqueness and non-empty
        assert isinstance(p["id"], str) and p["id"].strip(), f"Item {idx} has invalid ID"
        assert p["id"] not in seen_ids, f"Duplicate ID found: {p['id']}"
        seen_ids.add(p["id"])

        # Name non-empty
        assert isinstance(p["navn"], str) and p["navn"].strip()

        # Category
        assert p["kategori"] in VALID_CATEGORIES, f"Item {p['id']} has invalid category: {p['kategori']}"
        categories_found.add(p["kategori"])

        # Price
        assert isinstance(p["pris"], int) and p["pris"] > 0, f"Item {p['id']} has invalid price"

        # Specifications and socket_type
        assert isinstance(p["spesifikasjoner"], dict), f"Item {p['id']} 'spesifikasjoner' must be an object"
        if p["kategori"] in ("CPU", "Hovedkort"):
            assert "socket_type" in p["spesifikasjoner"], f"Item {p['id']} missing 'socket_type' in spesifikasjoner"
            socket = p["spesifikasjoner"]["socket_type"]
            assert isinstance(socket, str) and socket.strip(), f"Item {p['id']} has empty 'socket_type'"
            sockets_found.add(socket)

        # URL
        assert isinstance(p["url"], str) and p["url"].startswith("http")

    assert "CPU" in categories_found, "Missing CPU category in dataset"
    assert "Hovedkort" in categories_found, "Missing Hovedkort category in dataset"
    assert "AM5" in sockets_found, "Missing AM5 socket in dataset"
    assert "LGA 1700" in sockets_found, "Missing LGA 1700 socket in dataset"
