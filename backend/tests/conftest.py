import pytest

from kjopsveileder import agent


@pytest.fixture(autouse=True)
def uten_pauser(monkeypatch):
    """The cart's buttons pace their steps for the customer; the tests need no waiting."""
    monkeypatch.setattr(agent, "SJEKK_PAUSE_S", 0.0)
