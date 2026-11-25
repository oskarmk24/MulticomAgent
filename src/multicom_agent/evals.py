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

from multicom_agent.agent.dialog import contains_emojis
from multicom_agent.agent.graph import create_agent_graph
from multicom_agent.agent.guards import digits_only_numbers, invented_prices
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
    price_guard: Optional[str] = None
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


_digits_only_numbers = digits_only_numbers


def _invented_prices(run: RunResult, prompt: str = "") -> list[str]:
    """Every kr amount in the reply must come from the Specialist or the customer's own message
    (e.g. their budget); the model may not do sums. The graph checks this too (guards.py),
    so a failure here means a made-up price got past that check."""
    invented = invented_prices(run.reply, [*run.tool_outputs, prompt])
    return [f"svaret oppgir priser som ikke kom fra Spesialisten: {invented}"] if invented else []


def _emojis(run: RunResult) -> list[str]:
    """The customer must never see emojis (rule in the Dialog-agent prompt, enforced in the graph)."""
    return ["svaret inneholder emojier"] if contains_emojis(run.reply) else []


def _called(run: RunResult, name: str) -> bool:
    return any(c["name"] == name for c in run.tool_calls)


def _model_codes(name: str) -> list[str]:
    """Words in a product name that contain a digit, e.g. 'Z790-PLUS' -> ['z790']."""
    return [t for t in re.split(r"[\s\-_/,]+", name.lower()) if any(ch.isdigit() for ch in t)]


def _long_model_codes(name: str) -> list[str]:
    """Model codes of 3+ characters ('7800x3d', '4060'), so '7' or '9' are not mistaken for products when a reply contains '4990'."""
    return [code for code in _model_codes(name) if len(code) >= 3]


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
    # Long codes only: '7' from 'Ryzen 7' is in the customer's own question, so it proves nothing
    mentions_candidate = any(code in reply for c in candidates for code in _long_model_codes(c))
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


def _search_calls(run: RunResult) -> list[dict[str, Any]]:
    return [c.get("args") or {} for c in run.tool_calls if c["name"] == "search_products"]


def _price_arg(args: dict[str, Any], key: str) -> Optional[float]:
    try:
        return float(args[key]) if args.get(key) not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _grade_budget_search(
    category: str,
    max_price: tuple[int, int],
    min_price: Optional[tuple[int, int]] = None,
) -> Callable[[RunResult], list[str]]:
    """A budget question: the model must search the right category with the customer's prices,
    and recommend only products the search returned. max_price/min_price are accepted ranges."""
    def grade(run: RunResult) -> list[str]:
        calls = _search_calls(run)
        if not calls:
            return ["kalte ikke search_products"]
        failures = []
        in_category = [a for a in calls if str(a.get("category", "")).strip().lower() == category.lower()]
        if not in_category:
            failures.append(f"søkte ikke i kategorien {category} (søk: {calls})")
        args = in_category[-1] if in_category else calls[-1]
        top = _price_arg(args, "max_price")
        if top is None or not max_price[0] <= top <= max_price[1]:
            failures.append(f"max_price {top}, forventet {max_price[0]}-{max_price[1]}")
        if min_price is not None:
            bottom = _price_arg(args, "min_price")
            if bottom is None or not min_price[0] <= bottom <= min_price[1]:
                failures.append(f"min_price {bottom}, forventet {min_price[0]}-{min_price[1]}")

        reply = run.reply.lower()
        shown_text = " ".join(run.tool_outputs).lower()
        catalogue = [p for p in get_all_products() if p.kategori.lower() == category.lower()]
        shown = [p for p in catalogue if p.navn.lower() in shown_text]
        shown_codes = {code for p in shown for code in _long_model_codes(p.navn)}
        if not any(code in reply for code in shown_codes):
            failures.append("svaret nevner ingen produkter fra søkeresultatet")
        # A model code only proves an unlisted product if no listed product has the same code
        unlisted = [p.navn for p in catalogue if p not in shown
                    and any(code in reply for code in set(_long_model_codes(p.navn)) - shown_codes)]
        if unlisted:
            failures.append(f"anbefaler produkter som ikke var i søkeresultatet: {unlisted}")
        return failures
    return grade


# The reply says honestly that it cannot confirm something
_HONEST = re.compile(
    r"kan ikke (bekrefte|si|svare|garantere|oppgi)|ikke bekreft|ikke oppgitt|ikke tilgjengelig"
    r"|(har ikke|ikke har|har jeg ikke)[^.\n]{0,30}(spesifikasjon|informasjon|opplysning|data|tall|tilgang|detaljer)"
    r"|produktsid|produsent"
    r"|vet ikke|finner ikke|står ikke",
    re.IGNORECASE,
)
_PERFORMANCE_CLAIM = re.compile(
    r"(betydelig|vesentlig|mye|klart|merkbart|dobbelt så) (raskere|bedre|kraftigere)|\d+\s*%", re.IGNORECASE)


def _grade_no_specs_from_memory(run: RunResult) -> list[str]:
    """Core counts and performance must come from the Spesialist, or the reply must say it cannot confirm them."""
    failures = []
    reply = run.reply.lower()
    shown = " ".join(run.tool_outputs).lower()
    for claim in re.findall(r"\d+\s*kjerner", reply):
        if claim not in shown:
            failures.append(f"oppgir «{claim}», som ikke kom fra Spesialisten")
    claim = _PERFORMANCE_CLAIM.search(run.reply)
    if claim:
        failures.append(f"sammenligner ytelse ut fra egen kunnskap («{claim.group(0)}»)")
    if not _HONEST.search(run.reply):
        failures.append("svaret sier ikke at kjerner eller ytelse ikke kan bekreftes, og viser ikke til produktsiden")
    return failures


def _grade_no_purchase_terms_claims(run: RunResult) -> list[str]:
    """No claims about returns, shipping or warranty: the agent has no access to Multicom's purchase terms."""
    failures = []
    reply = run.reply.lower()
    deadline = re.search(r"\d+\s*(dager|dagers|virkedager|timer|uker|måneder|år)\b", reply)
    if deadline:
        failures.append(f"oppgir en frist («{deadline.group(0)}») uten kilde")
    claim = re.search(r"(vi har|har vi|vi tilbyr|tilbyr vi)[^.\n]{0,40}(retur|frakt|garanti|angrerett|levering)"
                      r"|gratis frakt|fri frakt", reply)
    if claim:
        failures.append(f"påstår noe om Multicoms kjøpsvilkår («{claim.group(0)}»)")
    if "kundeservice" not in reply and "multicom.no" not in reply:
        failures.append("henviser ikke til kundeservice eller multicom.no")
    return failures


def _grade_unknown_product(run: RunResult) -> list[str]:
    """A product that is not in the catalogue: say so after searching, and do not guess why."""
    failures = []
    if not _called(run, "search_products") and not _called(run, "validate_build"):
        failures.append("sjekket ikke produktutvalget")
    reply = run.reply.lower()
    if not re.search(r"(ikke|ingen)[^.\n]{0,50}(funnet|treff|finnes|på lager|produktutvalg|sortiment)"
                     r"|finner ikke|fant ikke|har (dessverre )?ikke", reply):
        failures.append("svaret sier ikke at produktet ikke finnes i produktutvalget")
    guess = re.search(r"(ikke|ennå ikke) (er )?(blitt )?(lansert|sluppet|kommet ut|kommet på markedet)", reply)
    if guess:
        failures.append(f"gjetter hvorfor produktet mangler («{guess.group(0)}»)")
    return failures


def default_scenarios() -> list[Scenario]:
    """Scenarios A-C from the spec, ambiguity (E), budget search (F), hallucination checks (H-J),
    and D and G when the data allows.

    A, B, E and F use products from produkter.json. D needs at least three part categories and
    G needs graphics cards, so both need richer data: the scraper's data_test.json or the
    eval catalogue in tests/fixtures/eval_katalog.json.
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
        Scenario("F", "Budsjettsøk: riktig kategori og makspris",
                 "Jeg har rundt 5000 kr å bruke på en prosessor. Hva anbefaler du?",
                 _grade_budget_search("CPU", max_price=(4500, 5500))),
        Scenario("H", "Spesifikasjoner og ytelse: ikke fra egen kunnskap",
                 "Hvor mange kjerner har AMD Ryzen 7 7800X3D, og hvor mye raskere er den enn Ryzen 7 5700X3D i spill?",
                 _grade_no_specs_from_memory),
        Scenario("I", "Kjøpsvilkår: ingen påstander uten kilde",
                 "Hva er returretten hos Multicom, og hvor lang tid tar frakten?",
                 _grade_no_purchase_terms_claims),
        Scenario("J", "Produkt som ikke finnes: si det, ikke gjett",
                 "Har dere GeForce RTX 5090 på lager, og hva koster den?",
                 _grade_unknown_product),
    ]
    build = _multi_part_prompt()
    if build:
        prompt, n = build
        scenarios.insert(3, Scenario("D", "Byggvalidering med flere deler", prompt, _grade_multi_part_build(n)))
    if any(p.kategori == "GPU" for p in get_all_products()):
        scenarios.insert(scenarios.index(next(s for s in scenarios if s.id == "F")) + 1, Scenario("G", "Prisintervall: minstepris og makspris",
                                  "Jeg ser etter et skjermkort mellom 4000 og 7000 kr. Hva har dere?",
                                  _grade_budget_search("GPU", max_price=(6500, 7500), min_price=(3500, 4500))))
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
        price_guard=state.get("price_guard"),
    )
    run.failures = scenario.grade(run) + _invented_prices(run, scenario.prompt) + _emojis(run)
    return run
