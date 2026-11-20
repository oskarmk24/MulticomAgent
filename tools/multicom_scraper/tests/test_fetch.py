"""Tests for polite fetching: back off when multicom.no is busy or failing. No network: requests.get is faked."""
import urllib.robotparser

import pytest
import requests

import scraper


class FakeResponse:
    def __init__(self, status, text="<html></html>", headers=None):
        self.status_code = status
        self.text = text
        self.headers = headers or {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}")


@pytest.fixture
def fake_get(monkeypatch):
    """Answer requests.get from a list of responses (or exceptions). Returns (responses, sleeps)."""
    robots = urllib.robotparser.RobotFileParser()
    robots.parse(["User-agent: *", "Allow: /"])
    monkeypatch.setattr(scraper, "_robots", robots)

    responses, sleeps = [], []

    def get(url, headers, timeout):
        item = responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(scraper.requests, "get", get)
    monkeypatch.setattr(scraper.time, "sleep", sleeps.append)
    return responses, sleeps


URL = "https://www.multicom.no/x/cat-p/c/p1"


def test_ok_page_is_fetched_without_waiting(fake_get):
    responses, sleeps = fake_get
    responses.append(FakeResponse(200, "hei"))
    assert scraper.fetch_html(URL) == "hei"
    assert sleeps == []


def test_429_waits_for_retry_after_then_retries(fake_get):
    responses, sleeps = fake_get
    responses += [FakeResponse(429, headers={"Retry-After": "7"}), FakeResponse(200, "hei")]
    assert scraper.fetch_html(URL) == "hei"
    assert sleeps == [7]


def test_5xx_without_retry_after_backs_off_doubling(fake_get):
    responses, sleeps = fake_get
    responses += [FakeResponse(503), FakeResponse(502), FakeResponse(200, "hei")]
    assert scraper.fetch_html(URL) == "hei"
    assert sleeps == [scraper.BACKOFF_SECONDS, scraper.BACKOFF_SECONDS * 2]


def test_retry_after_is_capped(fake_get):
    responses, sleeps = fake_get
    responses += [FakeResponse(429, headers={"Retry-After": "99999"}), FakeResponse(200)]
    scraper.fetch_html(URL)
    assert sleeps == [scraper.MAX_WAIT_SECONDS]


def test_gives_up_after_max_retries(fake_get):
    responses, sleeps = fake_get
    responses += [FakeResponse(503)] * (scraper.MAX_RETRIES + 1)
    with pytest.raises(requests.HTTPError):
        scraper.fetch_html(URL)
    assert len(sleeps) == scraper.MAX_RETRIES
    assert responses == []                                # exactly 1 + MAX_RETRIES requests


def test_connection_error_is_retried(fake_get):
    responses, sleeps = fake_get
    responses += [requests.ConnectionError("down"), FakeResponse(200, "hei")]
    assert scraper.fetch_html(URL) == "hei"
    assert len(sleeps) == 1


def test_404_is_not_retried(fake_get):
    responses, sleeps = fake_get
    responses.append(FakeResponse(404))
    with pytest.raises(requests.HTTPError):
        scraper.fetch_html(URL)
    assert sleeps == []


def test_pause_respects_a_longer_crawl_delay(fake_get, monkeypatch):
    _, sleeps = fake_get
    robots = urllib.robotparser.RobotFileParser()
    robots.parse(["User-agent: *", "Crawl-delay: 5", "Allow: /"])
    monkeypatch.setattr(scraper, "_robots", robots)
    scraper.pause()
    assert sleeps == [5]


def test_pause_never_goes_below_the_default_delay(fake_get):
    _, sleeps = fake_get
    scraper.pause()
    assert sleeps == [scraper.DELAY_SECONDS]
