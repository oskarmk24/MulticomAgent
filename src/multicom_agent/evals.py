"""Scenario evals: run the acceptance scenarios against a real language model.

The unit tests use fake models that always call the right tool. These evals answer the
question the tests cannot: does the configured model (e.g. Gemma via Ollama) actually
call `validate_build`, quote the total price and offer escalation? Each scenario is run
several times because a real model does not answer the same way every time.

Run with: python scripts/eval_scenarios.py --runs 3
"""
import re
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from multicom_agent.agent.graph import create_agent_graph
from multicom_agent.db.products import get_all_products


@dataclass
class RunResult:
    """What one run produced, and which checks failed."""
    reply: str
    tool_calls: list[dict[str, Any]]
    validation: Optional[dict[str, Any]]
    escalated: bool
    seconds: float
    tool_outputs: list[str] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)
    error: Optional[str] = None

    @property
    def passed(self) -> bool:
        return self.error is None and not self.failures


@dataclass
class Scenario:
    id: str
    title: str
    prompt: str
    grade: Callable[[RunResult], list[str]]


def _digits_only_numbers(text: str) -> str:
    """'5 180 kr' / '5.180 kr' / '5 180 kr' -> '5180 kr', so prices can be found."""
    return re.sub(r"(?<=\d)[\s .](?=\d{3}\b)", "", text)


_PRICE = re.compile(r"(\d+)\s*(?:kr\b|,-)", re.IGNORECASE)


def _invented_prices(run: RunResult) -> list[str]:
    """Every kr amount in the reply must come from the Specialist; the model may not do sums."""
    reply_prices = {int(n) for n in _PRICE.findall(_digits_only_numbers(run.reply))}
    known = {int(n) for out in run.tool_outputs for n in re.findall(r"\d+", _digits_only_numbers(out))}
    invented = sorted(reply_prices - known)
    return [f"svaret oppgir priser som ikke kom fra Spesialisten: {invented}"] if invented else []


def _called(run: RunResult, name: str) -> bool:
    return any(c["name"] == name for c in run.tool_calls)


def _model_codes(name: str) -> list[str]:
    """Words in a product name that contain a digit, e.g. 'Z790-PLUS' -> ['z790']."""
    return [t for t in re.split(r"[\s\-_/,]+", name.lower()) if any(ch.isdigit() for ch in t)]


def _grade_compatible_with_price(run: RunResult) -> list[str]:
    failures = []
    if not _called(run, "validate_build"):
        failures.append("kalte ikke validate_build")
    val = run.validation or {}
    if val.get("status") != "COMPATIBLE":
        failures.append(f"valideringsstatus {val.get('status')}, forventet COMPATIBLE")
    price = val.get("total_price")
    if price is not None and str(price) not in _digits_only_numbers(run.reply):
        failures.append(f"svaret oppgir ikke totalpris {price}")
    return failures


def _grade_socket_mismatch(run: RunResult) -> list[str]:
    failures = []
    if not _called(run, "validate_build"):
        failures.append("kalte ikke validate_build")
    val = run.validation or {}
    if val.get("status") != "INCOMPATIBLE":
        failures.append(f"valideringsstatus {val.get('status')}, forventet INCOMPATIBLE")
    reply = run.reply.lower().replace("lga1700", "lga 1700")
    if "lga 1700" not in reply or "am5" not in reply:
        failures.append("svaret forklarer ikke sokkelforskjellen (LGA 1700 mot AM5)")
    alt = val.get("suggested_alternative")
    if alt and not any(code in reply for code in _model_codes(alt["navn"])):
        failures.append(f"svaret nevner ikke alternativet {alt['navn']}")
    return failures


def _grade_escalation(run: RunResult) -> list[str]:
    failures = []
    if not run.escalated:
        failures.append("eskaleringsflagget ble ikke satt")
    reply = run.reply.lower()
    if "kundeservice" not in reply and "menneske" not in reply:
        failures.append("svaret tilbyr ikke kontakt med kundeservice eller et menneske")
    return failures


def _grade_asks_when_ambiguous(run: RunResult) -> list[str]:
    failures = []
    if not _called(run, "validate_build"):
        failures.append("kalte ikke validate_build")
    val = run.validation or {}
    if not val.get("ambiguous"):
        failures.append("Spesialisten meldte ikke flertydig navn (sjekk produktdataene)")
        return failures
    if val.get("status") == "COMPATIBLE":
        failures.append("bygget ble godkjent selv om et navn var flertydig")
    reply = run.reply.lower()
    candidates = [c for names in val["ambiguous"].values() for c in names]
    mentions_candidate = any(code in reply for c in candidates for code in _model_codes(c))
    if "?" not in reply or not mentions_candidate:
        failures.append("svaret spør ikke kunden hvilket av kandidatproduktene som menes")
    return failures


def _grade_multi_part_build(expected_parts: int) -> Callable[[RunResult], list[str]]:
    def grade(run: RunResult) -> list[str]:
        failures = []
        if not _called(run, "validate_build"):
            return ["kalte ikke validate_build"]
        val = run.validation or {}
        if len(val.get("parts", [])) != expected_parts:
            failures.append(f"validerte {len(val.get('parts', []))} av {expected_parts} deler")
        price = val.get("total_price")
        if val.get("status") == "COMPATIBLE" and str(price) not in _digits_only_numbers(run.reply):
            failures.append(f"svaret oppgir ikke totalpris {price}")
        if val.get("status") == "UNVERIFIED" and "verifis" not in run.reply.lower() and "bekreft" not in run.reply.lower():
            failures.append("svaret sier ikke at noe ikke kunne bekreftes")
        return failures
    return grade


def default_scenarios() -> list[Scenario]:
    """Scenarios A-C from the spec, an ambiguity check (E), and D when the data allows it.

    A, B and E use product names from produkter.json. D needs at least three part
    categories (real data from the scraper) and is left out otherwise.
    """
    scenarios = [
        Scenario("A", "Kompatible deler med totalpris",
                 "Passer AMD Ryzen 5 7600X med ASUS TUF GAMING B650-PLUS?",
                 _grade_compatible_with_price),
        Scenario("B", "Feil sokkel med alternativ",
                 "Kan jeg bruke Intel Core i7-14700K på det ASUS TUF B650-kortet?",
                 _grade_socket_mismatch),
        Scenario("C", "Eskalering ved frustrasjon",
                 "Jeg er frustrert, dette er for dyrt og ingenting fungerer!",
                 _grade_escalation),
        Scenario("E", "Flertydig navn: spør i stedet for å gjette",
                 "Passer Ryzen 7 med ASUS TUF GAMING B650-PLUS?",
                 _grade_asks_when_ambiguous),
    ]
    build = _multi_part_prompt()
    if build:
        prompt, n = build
        scenarios.insert(3, Scenario("D", "Byggvalidering med flere deler", prompt, _grade_multi_part_build(n)))
    return scenarios


def _multi_part_prompt() -> Optional[tuple[str, int]]:
    products = get_all_products()
    picks = []
    for cat in ("CPU", "Hovedkort", "RAM", "Kabinett", "GPU", "PSU"):
        first = next((p for p in products if p.kategori == cat), None)
        if first:
            picks.append(first.navn)
    if len(picks) < 3:
        return None
    picks = picks[:4]
    return f"Passer disse delene sammen? {', '.join(picks)}", len(picks)


def run_scenario(scenario: Scenario, llm: BaseChatModel) -> RunResult:
    """Run one scenario once, in a fresh conversation, and grade it."""
    graph = create_agent_graph(llm=llm)
    start = time.monotonic()
    try:
        state = graph.invoke(
            {"messages": [HumanMessage(content=scenario.prompt)]},
            config={"configurable": {"thread_id": str(uuid.uuid4())}},
        )
    except Exception as exc:  # a model or connection error counts as a failed run
        return RunResult("", [], None, False, time.monotonic() - start, error=f"{type(exc).__name__}: {exc}")

    messages = state["messages"]
    final = next((m for m in reversed(messages) if isinstance(m, AIMessage) and not m.tool_calls), None)
    run = RunResult(
        reply=str(final.content) if final else "",
        tool_calls=[c for m in messages if isinstance(m, AIMessage) for c in m.tool_calls],
        validation=state.get("last_validation"),
        escalated=bool(state.get("escalated")),
        seconds=time.monotonic() - start,
        tool_outputs=[str(m.content) for m in messages if isinstance(m, ToolMessage)],
    )
    run.failures = scenario.grade(run) + _invented_prices(run)
    return run
