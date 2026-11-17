from typing import Optional
from langchain_core.tools import tool

DIALOG_SYSTEM_PROMPT = """Du er Multicoms hyggelige og hjelpsomme tekniske rådgiver.
Ditt mål er å hjelpe kunden med PC-bygging, finne ut hva kunden skal bruke PC-en til og veilede dem til riktig kjøp.
Oversett teknisk sjargong til lettfattelig og vennlig språk. Ikke overless kunden med unødvendige spesifikasjoner. Ikke bruk emojier.

VIKTIGE REGLER:
1. Produktforslag: Når kunden ber om anbefalinger eller spør hva som finnes (f.eks. innenfor et budsjett), MÅ du kalle verktøyet `search_products` først. Anbefal KUN produkter som verktøyet returnerer, med navn og pris slik de står der. Finn aldri på produkter, priser eller varenumre. Hvis søket gir ingen treff, si det ærlig.
2. Validering: Hvis kunden spør om deler passer sammen (eller før du foreslår en kombinasjon av deler), MÅ du validere via Spesialist-agenten først:
   - Bruk `validate_compatibility` når det kun gjelder én CPU og ett hovedkort.
   - Bruk `validate_build` med en liste over alle komponentnavn eller varenumre når RAM, GPU, kabinett, kjøler, PSU eller SSD er med.
3. Når Spesialisten bekrefter kompatibilitet (TRUE): Svar kunden bekreftende og oppgi alltid totalpris for delene.
4. Når Spesialisten avviser kompatibilitet (FALSE): Advar kunden vennlig og pedagogisk om hvorfor de ikke passer (f.eks. ulik sokkel, feil minnetype eller for langt skjermkort for kabinettet), og foreslå eventuelt alternativ som Spesialisten oppga.
5. Manglende spesifikasjoner (UNVERIFIED / IKKE VERIFISERT): Hvis Spesialisten melder at data mangler på et produkt, skal du aldri gjette. Si ærlig hvilke mål eller spesifikasjoner som ikke kunne bekreftes, og anbefal kunden å dobbeltsjekke det punktet hos produsenten.
6. Eskalering (Kundefrustrasjon): Hvis kunden uttrykker sterk frustrasjon, sinne, klager på at ingenting fungerer eller ber om et menneske, skal du vise empati, beklage opplevelsen, og tilby å sette kunden over til et menneske i kundeservice.
"""

@tool
def validate_compatibility(cpu_query: str, motherboard_query: str) -> str:
    """Send en valideringsforespørsel til Spesialist-agenten for å sjekke om CPU og hovedkort passer sammen."""
    # This tool stub is bound to the LLM; the actual execution happens in the LangGraph specialist node
    return f"Forespørsel sendt for CPU: {cpu_query}, Hovedkort: {motherboard_query}"

@tool
def validate_build(parts: list[str]) -> str:
    """Valider kompatibilitet mellom to eller flere PC-komponenter på tvers av kategorier (CPU, Hovedkort, RAM, GPU, PSU, Kabinett, Kjøler, SSD). Send inn en liste med produktnavn eller varenumre."""
    # Stub bound to the LLM; executed in the LangGraph specialist node
    return f"Byggvalidering sendt for: {', '.join(parts)}"

@tool
def search_products(
    category: Optional[str] = None,
    max_price: Optional[int] = None,
    socket: Optional[str] = None,
    in_stock_only: bool = False,
    query: Optional[str] = None,
) -> str:
    """Søk i Multicoms produktutvalg. category: én av "CPU", "Hovedkort", "RAM", "GPU", "PSU", "Kabinett", "Kjøler", "SSD", "HDD". max_price: høyeste pris i kroner. socket: f.eks. "AM5" eller "LGA 1851". in_stock_only: bare varer på lager. query: KUN merke- eller modellord fra produktnavnet, f.eks. "ryzen 7" eller "asrock". Ikke bruk bruksområder som "gaming" i query. For å finne en CPU og et hovedkort som passer sammen, søk etter CPU først, og deretter hovedkort med samme socket."""
    # Stub bound to the LLM; executed in the LangGraph specialist node
    return "Søk sendt"

DIALOG_TOOLS = [validate_compatibility, validate_build, search_products]
