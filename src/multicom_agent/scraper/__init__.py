"""Scraper module for acquiring product data from Multicom."""
from multicom_agent.scraper.parser import (
    extract_socket_from_text,
    parse_price_string,
    normalize_product_record,
)
from multicom_agent.scraper.scraper import MulticomScraper

__all__ = [
    "extract_socket_from_text",
    "parse_price_string",
    "normalize_product_record",
    "MulticomScraper",
]
