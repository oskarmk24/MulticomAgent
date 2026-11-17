import pytest
from multicom_agent.agent.sentiment import analyze_sentiment

def test_sentiment_detects_frustration():
    res = analyze_sentiment("Jeg er frustrert, dette er for dyrt og ingenting fungerer!")
    assert res.should_escalate is True
    assert "frustrasjon" in res.reason.lower() or "misnøye" in res.reason.lower()

def test_sentiment_detects_request_for_human():
    res = analyze_sentiment("Kan jeg få snakke med et ekte menneske i kundeservice?")
    assert res.should_escalate is True
    assert "menneske" in res.reason.lower() or "kundeservice" in res.reason.lower()

def test_sentiment_normal_product_question_does_not_escalate():
    res = analyze_sentiment("Passer AMD Ryzen 5 7600X med ASUS TUF GAMING B650-PLUS?")
    assert res.should_escalate is False
    assert res.reason is None

def test_sentiment_neutral_greeting_does_not_escalate():
    res = analyze_sentiment("Hei, jeg skal bygge en ny gaming-PC med et budsjett på 15000 kr.")
    assert res.should_escalate is False
    assert res.reason is None


@pytest.mark.parametrize("text", [
    "Hva er åpningstidene til kundeservice?",
    "Er 5000 kr for dyrt for en CPU?",
    "Hvordan kontakter jeg kundeservice om en retur?",
])
def test_ordinary_questions_mentioning_service_or_price_do_not_escalate(text):
    assert analyze_sentiment(text).should_escalate is False


@pytest.mark.parametrize("text", [
    "Kan du sette meg over til kundeservice?",
    "Jeg vil prate med en ansatt",
    "Dette føles som lureri",
])
def test_explicit_requests_and_complaints_escalate(text):
    assert analyze_sentiment(text).should_escalate is True
