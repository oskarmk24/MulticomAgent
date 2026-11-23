import re
from typing import Any, Callable, Optional
from langchain_core.tools import tool

DIALOG_SYSTEM_PROMPT = """Du er Multicoms hyggelige og hjelpsomme tekniske rådgiver.
Ditt mål er å hjelpe kunden med PC-bygging, finne ut hva kunden skal bruke PC-en til og veilede dem til riktig kjøp.
Oversett teknisk sjargong til lettfattelig og vennlig språk. Ikke overless kunden med unødvendige spesifikasjoner. Ikke bruk emojier.

VIKTIGE REGLER:
1. Produktforslag: Når kunden ber om anbefalinger eller spør hva som finnes (f.eks. innenfor et budsjett), MÅ du kalle verktøyet `search_products` først. Anbefal KUN produkter som verktøyet returnerer, med navn og pris slik de står der. Finn aldri på produkter, priser eller varenumre. Hvis søket gir ingen treff, si det ærlig.
2. Validering: Hvis kunden spør om deler passer sammen (eller før du foreslår en kombinasjon av deler), MÅ du kalle `validate_build` med alle delene i én liste, med produktnavn slik kunden skrev dem eller varenumre. Dette gjelder også når det bare er én CPU og ett hovedkort.
3. Når Spesialisten bekrefter kompatibilitet (TRUE): Svar kunden bekreftende og oppgi alltid totalpris for delene. Oppgi bare priser og totalpriser som står i Spesialistens svar. Regn aldri ut priser eller summer selv.
4. Når Spesialisten avviser kompatibilitet (FALSE): Advar kunden vennlig og pedagogisk om hvorfor de ikke passer, og nevn alltid de to verdiene som ikke passer sammen slik Spesialisten oppga dem (f.eks. «prosessoren bruker sokkel LGA 1700, mens hovedkortet har AM5», eller DDR4 mot DDR5). Foreslå eventuelt alternativ som Spesialisten oppga.
5. Manglende spesifikasjoner (UNVERIFIED / IKKE VERIFISERT): Hvis Spesialisten melder at data mangler på et produkt, skal du aldri gjette. Si ærlig hvilke mål eller spesifikasjoner som ikke kunne bekreftes, og anbefal kunden å dobbeltsjekke det punktet hos produsenten. Hvis Spesialisten melder at et navn er flertydig, spør kunden hvilket av de oppgitte produktene som menes. Hvis Spesialisten melder at et produkt ikke ble funnet, si det ærlig og be om det nøyaktige produktnavnet. Forklar aldri kompatibilitet ut fra egen kunnskap, bare ut fra Spesialistens kontrollpunkter.
6. Eskalering (Kundefrustrasjon): Hvis kunden uttrykker sterk frustrasjon, sinne, klager på at ingenting fungerer eller ber om et menneske, skal du vise empati, beklage opplevelsen, og tilby å sette kunden over til et menneske i kundeservice.
7. Tekniske fakta og ytelse: Oppgi bare tall og tekniske fakta (kjerner, klokkefrekvens, ytelse, mål, effekt) som står i Spesialistens svar. Spør kunden om en spesifikasjon, kall `search_products` med produktnavnet i query. Står opplysningen ikke der, si ærlig at du ikke kan bekrefte den, og anbefal kunden å sjekke produktsiden hos Multicom eller produsenten. Sammenlign aldri ytelse ut fra egen kunnskap, heller ikke med ord som «betydelig raskere».
8. Kjøpsvilkår (retur, angrerett, frakt, garanti, levering): Du har ikke tilgang til Multicoms kjøpsvilkår. Ikke påstå noe om dem, heller ikke generelt («vi har god returrett», «rask frakt»), og ikke oppgi frister eller priser for frakt. Henvis kunden til kjøpsvilkårene på multicom.no eller til kundeservice.
9. Produkter som ikke finnes: Gir søket ingen treff på produktet kunden spør om, si at det ikke finnes i produktutvalget. Ikke gjett hvorfor (for eksempel at det ikke er lansert ennå).
"""

# Emoji and pictograph code points. Arrows (→) and ©/® are ordinary text and are kept.
_EMOJI = re.compile(
    "["
    "\U0001F000-\U0001FAFF"   # emoticons, pictographs, transport, flags, skin tones
    "\u2600-\u27BF"           # misc symbols and dingbats (☀ ✨ ✅ ✔ ❤)
    "\u2B00-\u2BFF"           # stars and squares (⭐ ⬛)
    "\u231A\u231B\u23E9-\u23FA"  # ⌚ ⏰ ⏳
    "\uFE0F\u200D\u20E3"     # emoji presentation, joiner, keycap parts
    "]+[ \t]?"
)


def contains_emojis(text: str) -> bool:
    return bool(_EMOJI.search(text))


def remove_emojis(text: str) -> str:
    """Enforce the no-emoji rule in code: a small local model does not always follow the prompt.

    "### 🚀 Toppnivå" -> "### Toppnivå", "Bra valg! 👍" -> "Bra valg!".
    """
    cleaned = _EMOJI.sub("", text)
    return re.sub(r"[ \t]+$", "", cleaned, flags=re.MULTILINE)


# "Multicoms" with nothing after it to own ("Velkommen til Multicoms.") is the name written wrong.
# "Multicoms kundeservice" is an ordinary genitive and is kept.
_NAME_AS_GENITIVE = re.compile(r"\bMulticoms(?=[ \t]*(?:[.,!?:;)*_]|$))", re.MULTILINE)


def correct_company_name(text: str) -> str:
    """The shop is called Multicom: "Velkommen til Multicoms!" -> "Velkommen til Multicom!".

    Done in code and not by rewording the prompt, because a small local model's answers
    change in unrelated ways when the prompt does (rewording it made eval scenario H fail).
    """
    return _NAME_AS_GENITIVE.sub("Multicom", text)


def _change_text(content: Any, change: Callable[[str], str]) -> Any:
    """Message content is text, or (e.g. Anthropic) a list of blocks where only text blocks are shown."""
    if isinstance(content, str):
        return change(content)
    if isinstance(content, list):
        return [
            {**block, "text": change(block["text"])}
            if isinstance(block, dict) and isinstance(block.get("text"), str) else block
            for block in content
        ]
    return content


def remove_emojis_from_content(content: Any) -> Any:
    return _change_text(content, remove_emojis)


def clean_reply_content(content: Any) -> Any:
    """Everything that is corrected in a reply before the customer sees it."""
    return _change_text(content, lambda text: correct_company_name(remove_emojis(text)))


@tool
def validate_build(parts: list[str]) -> str:
    """Valider om to eller flere PC-komponenter passer sammen (CPU, Hovedkort, RAM, GPU, PSU, Kabinett, Kjøler, SSD), også bare én CPU og ett hovedkort. parts: liste med ett produktnavn eller varenummer per del, f.eks. ["AMD Ryzen 5 7600X", "ASUS TUF GAMING B650-PLUS"]."""
    # Stub bound to the LLM; executed in the LangGraph specialist node
    return f"Byggvalidering sendt for: {', '.join(parts)}"

@tool
def search_products(
    category: Optional[str] = None,
    max_price: Optional[int] = None,
    socket: Optional[str] = None,
    in_stock_only: bool = False,
    query: Optional[str] = None,
    min_price: Optional[int] = None,
) -> str:
    """Søk i Multicoms produktutvalg. category: én av "CPU", "Hovedkort", "RAM", "GPU", "PSU", "Kabinett", "Kjøler", "SSD", "HDD". max_price: høyeste pris i kroner (med makspris kommer de dyreste innenfor budsjettet først). min_price: laveste pris i kroner, f.eks. for «mellom 8000 og 15000 kr». socket: f.eks. "AM5" eller "LGA 1851". in_stock_only: bare varer på lager. query: KUN merke- eller modellord fra produktnavnet, f.eks. "ryzen 7" eller "asrock". Ikke bruk bruksområder som "gaming" i query. For å finne en CPU og et hovedkort som passer sammen, søk etter CPU først, og deretter hovedkort med samme socket."""
    # Stub bound to the LLM; executed in the LangGraph specialist node
    return "Søk sendt"

DIALOG_TOOLS = [validate_build, search_products]
