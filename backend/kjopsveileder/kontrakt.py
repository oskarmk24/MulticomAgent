"""The contract with the widget. Mirrors widget/src/typer.ts; change both together."""

from typing import Annotated, Literal, Optional, Union

from pydantic import BaseModel, Field


class Vare(BaseModel):
    varenr: str
    navn: str
    pris: float = 0
    kategori: Optional[str] = None
    url: Optional[str] = None
    lagerstatus: Optional[str] = None
    antall: Optional[int] = None
    # The day price and stock status were collected (YYYY-MM-DD), for scraped data that is not live.
    data_hentet: Optional[str] = None


Status = Literal["ok", "feil", "ikke_verifisert"]


class Kontrollpunkt(BaseModel):
    status: Status
    tittel: str
    forklaring: str


class TekstBlokk(BaseModel):
    type: Literal["tekst"] = "tekst"
    tekst: str
    # An error message, not an answer: the widget shows it but leaves it out of the history it
    # sends back, so the model does not take "noe gikk galt" for its own answer to the question.
    feil: Optional[bool] = None


class ProduktkortBlokk(BaseModel):
    type: Literal["produktkort"] = "produktkort"
    vare: Vare
    begrunnelse: Optional[str] = None
    # The item number of a part in the cart this one would replace (a motherboard with the right
    # socket for one that does not fit). The widget then offers "Bytt ut" instead of "Legg i handlevogn".
    erstatter: Optional[str] = None


class KompatibilitetBlokk(BaseModel):
    type: Literal["kompatibilitet"] = "kompatibilitet"
    tittel: str
    punkter: list[Kontrollpunkt]


class Huskepunkt(BaseModel):
    """Something a PC build in the cart lacks. "usikker" when the product data does not say."""

    alvor: Literal["mangler", "usikker"]
    tittel: str
    forklaring: str
    kategori: Optional[str] = None  # the kind of part that is missing, if it is a part


class HuskelisteBlokk(BaseModel):
    """The checklist before checkout (FK6): kept apart from the compatibility check, because a
    missing part is not a part that does not fit."""

    type: Literal["huskeliste"] = "huskeliste"
    tittel: str
    punkter: list[Huskepunkt]
    kort: list[ProduktkortBlokk] = []  # parts that would fill a gap, e.g. coolers for the socket
    sporsmal: list[str] = []  # follow-up questions about the missing parts
    # Folded to one line unless the customer asked for it ("mangler jeg noe?"): after the cart
    # check, the full list on top of everything else was too much at once.
    apen: bool = False


class ForslagBlokk(BaseModel):
    type: Literal["forslag"] = "forslag"
    sporsmal: list[str]


class KundeserviceBlokk(BaseModel):
    type: Literal["kundeservice"] = "kundeservice"
    tekst: str


Blokk = Annotated[
    Union[TekstBlokk, ProduktkortBlokk, KompatibilitetBlokk, HuskelisteBlokk, ForslagBlokk, KundeserviceBlokk],
    Field(discriminator="type"),
]


class TrinnHendelse(BaseModel):
    type: Literal["trinn"] = "trinn"
    tekst: str


class TekstDeltaHendelse(BaseModel):
    """A piece of the model's text as it is written. The widget appends it to the current text block."""

    type: Literal["tekst_delta"] = "tekst_delta"
    tekst: str


class BlokkHendelse(BaseModel):
    type: Literal["blokk"] = "blokk"
    blokk: Blokk


class FerdigHendelse(BaseModel):
    type: Literal["ferdig"] = "ferdig"


Hendelse = Union[TrinnHendelse, TekstDeltaHendelse, BlokkHendelse, FerdigHendelse]

Inngang = Literal["produkt", "handlevogn", "generell"]


class Kontekst(BaseModel):
    inngang: Inngang = "generell"
    produkt: Optional[Vare] = None
    handlevogn: list[Vare] = []


class Tidligere(BaseModel):
    """One earlier turn, as plain text. The backend keeps no sessions; the widget sends the history."""

    rolle: Literal["kunde", "veileder"]
    tekst: str


class ChatForesporsel(BaseModel):
    melding: Optional[str] = Field(None, max_length=2000, description="None = the customer just opened the panel")
    kontekst: Kontekst = Kontekst()
    historikk: list[Tidligere] = Field(default_factory=list, max_length=40)
