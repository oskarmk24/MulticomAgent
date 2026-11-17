from typing import Optional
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
"""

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
) -> str:
    """Søk i Multicoms produktutvalg. category: én av "CPU", "Hovedkort", "RAM", "GPU", "PSU", "Kabinett", "Kjøler", "SSD", "HDD". max_price: høyeste pris i kroner. socket: f.eks. "AM5" eller "LGA 1851". in_stock_only: bare varer på lager. query: KUN merke- eller modellord fra produktnavnet, f.eks. "ryzen 7" eller "asrock". Ikke bruk bruksområder som "gaming" i query. For å finne en CPU og et hovedkort som passer sammen, søk etter CPU først, og deretter hovedkort med samme socket."""
    # Stub bound to the LLM; executed in the LangGraph specialist node
    return "Søk sendt"

DIALOG_TOOLS = [validate_build, search_products]
