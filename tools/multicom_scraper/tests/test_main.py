"""Tests for the full run: limit, resume and the Excel-friendly CSV. No network: a fake site is used."""
import csv

import pytest

import scraper
from scraper import category_page_url


def product_page(name):
    return f"""<script type="application/ld+json">
    {{"@type": "Product", "name": "{name}", "offers": {{"price": "100", "priceCurrency": "NOK"}}}}
    </script>"""


def category_page(*product_ids):
    return "".join(f'<a href="/{p}/cat-p/c/p{p}">x</a>' for p in product_ids)


@pytest.fixture
def fake_run(monkeypatch, tmp_path):
    """Two fake categories, A (products 1-3) and B (products 4-5). Returns (csv_path, fetched_urls)."""
    monkeypatch.setattr(scraper, "CATEGORIES", {"A": "/a", "B": "/b"})
    out = tmp_path / "out.csv"
    monkeypatch.setattr(scraper, "OUTPUT_FILE", str(out))
    monkeypatch.setattr(scraper.time, "sleep", lambda s: None)

    pages = {
        category_page_url("/a", 1): category_page(1, 2, 3),
        category_page_url("/b", 1): category_page(4, 5),
    }
    for p in range(1, 6):
        pages[f"https://www.multicom.no/{p}/cat-p/c/p{p}"] = product_page(f"Produkt {p} æøå")

    fetched = []

    def fake_fetch(url):
        fetched.append(url)
        return pages.get(url, "")

    monkeypatch.setattr(scraper, "fetch_html", fake_fetch)
    return out, fetched


def read_rows(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=";"))


def test_limit_scrapes_only_n_products_mixed_across_categories(fake_run):
    out, fetched = fake_run
    scraper.main(["--limit", "3"])
    names = [r["name"] for r in read_rows(out)]
    assert names == ["Produkt 1 æøå", "Produkt 4 æøå", "Produkt 2 æøå"]   # alternates A, B, A
    # Limited run reads only page 1 per category: 2 category pages + 3 products
    assert len(fetched) == 5


def test_default_limit_is_10():
    assert scraper.parse_args([]).limit == 10
    assert scraper.parse_args(["--all", "--multicom-approved"]).all is True


def test_all_requires_multicom_approval():
    with pytest.raises(SystemExit):
        scraper.parse_args(["--all"])


def test_second_run_resumes_and_writes_one_header(fake_run):
    out, _ = fake_run
    scraper.main(["--limit", "2"])
    scraper.main(["--limit", "2"])
    rows = read_rows(out)
    assert len(rows) == 4
    assert len({r["url"] for r in rows}) == 4            # no product scraped twice
    raw = out.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")               # BOM so Excel reads UTF-8
    assert raw.count(b"\xef\xbb\xbf") == 1               # ...only once, not again on append
    assert raw.count(b"url;name;price") == 1             # header only once


def test_category_is_saved_on_each_row(fake_run):
    out, _ = fake_run
    scraper.main(["--limit", "2"])
    assert [r["category"] for r in read_rows(out)] == ["A", "B"]


def test_product_in_two_categories_belongs_to_the_first(fake_run, monkeypatch):
    out, _ = fake_run
    pages = {
        category_page_url("/a", 1): category_page(1),
        category_page_url("/b", 1): category_page(1, 4),        # product 1 is listed in B too
    }
    old_fetch = scraper.fetch_html
    monkeypatch.setattr(scraper, "fetch_html", lambda url: pages.get(url) or old_fetch(url))
    scraper.main(["--limit", "10"])
    rows = read_rows(out)
    assert [(r["name"], r["category"]) for r in rows] == [("Produkt 1 æøå", "A"), ("Produkt 4 æøå", "B")]


def test_all_flag_scrapes_everything(fake_run):
    out, _ = fake_run
    scraper.main(["--all", "--multicom-approved"])
    assert len(read_rows(out)) == 5


# ---------- The agreed maximum (Multicom: about 10 000 products, once) ----------

def test_agreed_maximum_is_10000():
    assert scraper.MAX_PRODUCTS_TOTAL == 10_000


def test_all_stops_at_the_agreed_maximum(fake_run, monkeypatch):
    out, _ = fake_run
    monkeypatch.setattr(scraper, "MAX_PRODUCTS_TOTAL", 3)
    scraper.main(["--all", "--multicom-approved"])
    assert len(read_rows(out)) == 3


def test_maximum_counts_products_from_earlier_runs(fake_run, monkeypatch):
    out, _ = fake_run
    monkeypatch.setattr(scraper, "MAX_PRODUCTS_TOTAL", 3)
    scraper.main(["--limit", "2"])
    scraper.main(["--limit", "2"])                       # only room for 1 more
    assert len(read_rows(out)) == 3


def test_no_requests_once_the_maximum_is_reached(fake_run, monkeypatch):
    out, fetched = fake_run
    monkeypatch.setattr(scraper, "MAX_PRODUCTS_TOTAL", 2)
    scraper.main(["--limit", "2"])
    fetched.clear()
    scraper.main(["--all", "--multicom-approved"])
    assert fetched == []                                  # not even the category pages
    assert len(read_rows(out)) == 2


# ---------- Stop when the site seems to struggle ----------

def test_run_stops_after_too_many_failures_in_a_row(fake_run, monkeypatch):
    out, fetched = fake_run
    monkeypatch.setattr(scraper, "MAX_CONSECUTIVE_FAILURES", 2)
    old_fetch = scraper.fetch_html

    def failing_products(url):
        if "/cat-p/" in url:
            fetched.append(url)
            raise RuntimeError("503 from site")
        return old_fetch(url)

    monkeypatch.setattr(scraper, "fetch_html", failing_products)
    scraper.main(["--limit", "5"])
    product_requests = [u for u in fetched if "/cat-p/" in u]
    assert len(product_requests) == 2                     # stopped, did not try products 3-5
    assert read_rows(out) == []


def test_one_failure_does_not_stop_the_run(fake_run, monkeypatch):
    out, _ = fake_run
    monkeypatch.setattr(scraper, "MAX_CONSECUTIVE_FAILURES", 2)
    old_fetch = scraper.fetch_html

    def first_product_fails(url):
        if url.endswith("/p1"):
            raise RuntimeError("404")
        return old_fetch(url)

    monkeypatch.setattr(scraper, "fetch_html", first_product_fails)
    scraper.main(["--limit", "5"])
    assert len(read_rows(out)) == 4


def test_complete_pcs_come_last_in_a_limited_run():
    # The agent skips complete PCs, so the default 10 should all be parts the agent can use
    assert list(scraper.CATEGORIES)[-1] == "Stasjonær PC"
    assert "Stasjonær PC" not in list(scraper.CATEGORIES)[:scraper.DEFAULT_LIMIT]


OLD_FIELDNAMES = ["url", "name", "price", "currency", "availability", "brand", "sku", "category", "specs"]


def test_csv_from_before_the_new_columns_is_upgraded_in_place(fake_run):
    out, _ = fake_run
    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=OLD_FIELDNAMES, delimiter=";")
        w.writeheader()
        w.writerow({"url": "https://www.multicom.no/old/cat-p/c/p9", "name": "Old æøå", "price": "1",
                    "currency": "NOK", "availability": "InStock", "brand": "", "sku": "9",
                    "category": "A", "specs": "{}"})

    scraper.main(["--limit", "1"])

    rows = read_rows(out)
    assert [r["name"] for r in rows] == ["Old æøå", "Produkt 1 æøå"]
    assert list(rows[0]) == scraper.FIELDNAMES             # new header
    assert rows[0]["sku"] == "9" and rows[0]["mpn"] == ""  # old row kept, new fields empty
    raw = out.read_bytes()
    assert raw.count(b"\xef\xbb\xbf") == 1
    assert raw.count(b"url;name;price") == 1
