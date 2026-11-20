"""Unit tests for category listing (step 3.4). None of these touch the network."""
import os

import pytest

import scraper
from scraper import category_page_url, extract_product_links, list_category

P1 = "https://www.multicom.no/ssd-a/cat-p/c/p111"
P2 = "https://www.multicom.no/ssd-b/cat-p/c/p222"
P3 = "https://www.multicom.no/ssd-c/cat-p/c/p333"


def page(*hrefs):
    return "<html><body>" + "".join(f'<a href="{h}">x</a>' for h in hrefs) + "</body></html>"


# ---------- extract_product_links ----------

def test_page_url_format():
    assert category_page_url("/lagring/cat-c/c1004750", 2) == \
        "https://www.multicom.no/lagring/cat-c/c1004750/pi_2/ps_100"


def test_finds_relative_and_absolute_product_links():
    html = page("/ssd-a/cat-p/c/p111", P2)
    assert extract_product_links(html) == [P1, P2]


def test_category_number_in_link_is_normalised():
    # Real format on category pages; the same product from two categories must give one URL
    html = page("/ssd-a/cat-p/c1004750/p111", "/ssd-a/cat-p/c1004749/p111")
    assert extract_product_links(html) == [P1]


def test_skips_configurator_links():
    html = page("/multicom-2-bay-nas-konfigurator/system/p1500030008/c_1004750", "/ssd-a/cat-p/c/p111")
    assert extract_product_links(html) == [P1]


def test_ignores_non_product_links():
    html = page("/lagring/cat-c/c1004750", "/kundeservice", "https://facebook.com/x", "/ssd-a/cat-p/c/p111")
    assert extract_product_links(html) == [P1]


def test_removes_duplicates_and_query_strings():
    # Product cards often link the same product twice (image + title)
    html = page("/ssd-a/cat-p/c/p111", "/ssd-a/cat-p/c/p111?ref=list", "/ssd-a/cat-p/c/p111#reviews")
    assert extract_product_links(html) == [P1]


# ---------- list_category paging, with fake pages instead of the network ----------

@pytest.fixture
def fake_site(monkeypatch):
    """Replace fetch_html with a dict lookup and turn off the delay. Returns the list of fetched URLs."""
    pages = {}
    fetched = []

    def fake_fetch(url):
        fetched.append(url)
        return pages.get(url, page())     # unknown page -> no products

    monkeypatch.setattr(scraper, "fetch_html", fake_fetch)
    monkeypatch.setattr(scraper.time, "sleep", lambda s: None)
    return pages, fetched


def test_stops_at_empty_page(fake_site):
    pages, fetched = fake_site
    pages[category_page_url("/cat", 1)] = page(P1, P2)
    pages[category_page_url("/cat", 2)] = page(P3)
    assert list_category("/cat") == [P1, P2, P3]
    assert len(fetched) == 3              # pages 1, 2 and the empty page 3


def test_stops_when_site_repeats_last_page(fake_site):
    # Some shops show the last page again for page numbers that are too high
    pages, fetched = fake_site
    pages[category_page_url("/cat", 1)] = page(P1)
    pages[category_page_url("/cat", 2)] = page(P2)
    pages[category_page_url("/cat", 3)] = page(P2)
    assert list_category("/cat") == [P1, P2]
    assert len(fetched) == 3


def test_max_pages_is_a_hard_limit(fake_site):
    pages, fetched = fake_site
    for n in range(1, 10):
        pages[category_page_url("/cat", n)] = page(f"/p-{n}/cat-p/c/p{n}")
    assert len(list_category("/cat", max_pages=2)) == 2
    assert len(fetched) == 2


# ---------- Test on the real saved Lagring page 1 ----------
# Skipped until you have run:  python save_fixture.py category

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "category.html")


@pytest.mark.skipif(not os.path.exists(FIXTURE), reason="run: python save_fixture.py category")
def test_real_category_page():
    with open(FIXTURE, encoding="utf-8") as f:
        links = extract_product_links(f.read())
    print(f"\n{len(links)} product links, first 5:")
    for u in links[:5]:
        print("  ", u)
    # The saved Lagring page 1 has 96 products + 4 NAS configurators (skipped) = 100 items.
    # Clearly more would mean other product widgets on the page (e.g. "popular products").
    assert len(links) == 96
    assert all("/cat-p/c/p" in u for u in links)
