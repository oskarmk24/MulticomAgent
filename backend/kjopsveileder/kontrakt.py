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


Status = Literal["ok", "feil", "ikke_verifisert"]


class Kontrollpunkt(BaseModel):
    status: Status
    tittel: str
    forklaring: str


class TekstBlokk(BaseModel):
    type: Literal["tekst"] = "tekst"
    tekst: str


class ProduktkortBlokk(BaseModel):
    type: Literal["produktkort"] = "produktkort"
    vare: Vare
    begrunnelse: Optional[str] = None


class KompatibilitetBlokk(BaseModel):
    type: Literal["kompatibilitet"] = "kompatibilitet"
    tittel: str
    punkter: list[Kontrollpunkt]


class ForslagBlokk(BaseModel):
    type: Literal["forslag"] = "forslag"
    sporsmal: list[str]


class KundeserviceBlokk(BaseModel):
    type: Literal["kundeservice"] = "kundeservice"
    tekst: str


Blokk = Annotated[
    Union[TekstBlokk, ProduktkortBlokk, KompatibilitetBlokk, ForslagBlokk, KundeserviceBlokk],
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
