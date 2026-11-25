"""Switchable language model: Ollama locally, Anthropic hosted. Chosen with LLM_PROVIDER.

Both adapters speak one small neutral format, so the agent loop does not know which one runs.
A turn streams text pieces (`str`) and ends with one `Tur` holding the full text and any tool calls.
"""

import json
import os
import uuid
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Literal, Optional, Protocol, Union

import httpx


@dataclass
class Verktoykall:
    id: str
    navn: str
    argumenter: dict[str, Any]


@dataclass
class Melding:
    rolle: Literal["user", "assistant", "tool"]
    tekst: str = ""
    verktoykall: list[Verktoykall] = field(default_factory=list)
    # For rolle="tool": which call this answers.
    svar_pa: Optional[Verktoykall] = None


@dataclass
class Verktoy:
    navn: str
    beskrivelse: str
    parametre: dict[str, Any]  # JSON Schema for the arguments


@dataclass
class Tur:
    tekst: str
    verktoykall: list[Verktoykall]


class Sprakmodell(Protocol):
    navn: str

    def tur(self, system: str, meldinger: list[Melding], verktoy: list[Verktoy]) -> AsyncIterator[Union[str, Tur]]: ...


# ---------- Anthropic ----------

class AnthropicModell:
    def __init__(self, modell: Optional[str] = None, max_tokens: int = 2048):
        from anthropic import AsyncAnthropic

        self.klient = AsyncAnthropic()  # reads ANTHROPIC_API_KEY
        self.modell = modell or os.getenv("LLM_MODEL") or "claude-haiku-5-5"
        self.max_tokens = max_tokens
        self.navn = f"anthropic/{self.modell}"

    @staticmethod
    def _meldinger(meldinger: list[Melding]) -> list[dict[str, Any]]:
        ut: list[dict[str, Any]] = []
        for m in meldinger:
            if m.rolle == "tool":
                assert m.svar_pa is not None
                blokk = {"type": "tool_result", "tool_use_id": m.svar_pa.id, "content": m.tekst}
                # Consecutive tool results belong in one user message.
                if ut and ut[-1]["role"] == "user" and isinstance(ut[-1]["content"], list) and ut[-1]["content"][0].get("type") == "tool_result":
                    ut[-1]["content"].append(blokk)
                else:
                    ut.append({"role": "user", "content": [blokk]})
            elif m.rolle == "assistant":
                innhold: list[dict[str, Any]] = []
                if m.tekst:
                    innhold.append({"type": "text", "text": m.tekst})
                innhold += [{"type": "tool_use", "id": k.id, "name": k.navn, "input": k.argumenter} for k in m.verktoykall]
                ut.append({"role": "assistant", "content": innhold or [{"type": "text", "text": "…"}]})
            else:
                ut.append({"role": "user", "content": m.tekst})
        return ut

    async def tur(self, system: str, meldinger: list[Melding], verktoy: list[Verktoy]) -> AsyncIterator[Union[str, Tur]]:
        async with self.klient.messages.stream(
            model=self.modell,
            max_tokens=self.max_tokens,
            system=system,
            messages=self._meldinger(meldinger),
            tools=[{"name": v.navn, "description": v.beskrivelse, "input_schema": v.parametre} for v in verktoy],
        ) as strom:
            async for biter in strom.text_stream:
                yield biter
            svar = await strom.get_final_message()
        tekst = "".join(b.text for b in svar.content if b.type == "text")
        kall = [Verktoykall(id=b.id, navn=b.name, argumenter=dict(b.input)) for b in svar.content if b.type == "tool_use"]
        yield Tur(tekst=tekst, verktoykall=kall)


# ---------- Ollama ----------

class OllamaModell:
    def __init__(self, modell: Optional[str] = None, base_url: Optional[str] = None):
        self.modell = modell or os.getenv("LLM_MODEL") or "gemma4:e4b"
        self.base_url = (base_url or os.getenv("OLLAMA_BASE_URL") or "http://localhost:11434").rstrip("/")
        self.navn = f"ollama/{self.modell}"

    @staticmethod
    def _meldinger(system: str, meldinger: list[Melding]) -> list[dict[str, Any]]:
        ut: list[dict[str, Any]] = [{"role": "system", "content": system}]
        for m in meldinger:
            if m.rolle == "tool":
                ut.append({"role": "tool", "content": m.tekst, "tool_name": m.svar_pa.navn if m.svar_pa else ""})
            elif m.rolle == "assistant":
                rad: dict[str, Any] = {"role": "assistant", "content": m.tekst}
                if m.verktoykall:
                    rad["tool_calls"] = [{"function": {"name": k.navn, "arguments": k.argumenter}} for k in m.verktoykall]
                ut.append(rad)
            else:
                ut.append({"role": "user", "content": m.tekst})
        return ut

    async def tur(self, system: str, meldinger: list[Melding], verktoy: list[Verktoy]) -> AsyncIterator[Union[str, Tur]]:
        kropp = {
            "model": self.modell,
            "messages": self._meldinger(system, meldinger),
            "tools": [{"type": "function", "function": {"name": v.navn, "description": v.beskrivelse, "parameters": v.parametre}} for v in verktoy],
            "stream": True,
            "options": {"temperature": 0},
            # Keep the model loaded between questions (Ollama's own default is 5 minutes).
            "keep_alive": os.getenv("OLLAMA_KEEP_ALIVE") or "60m",
        }
        tekst, kall = "", []
        async with httpx.AsyncClient(timeout=httpx.Timeout(120, connect=5)) as klient:
            async with klient.stream("POST", f"{self.base_url}/api/chat", json=kropp) as svar:
                svar.raise_for_status()
                async for linje in svar.aiter_lines():
                    if not linje.strip():
                        continue
                    del_ = json.loads(linje)
                    melding = del_.get("message") or {}
                    if melding.get("content"):
                        tekst += melding["content"]
                        yield melding["content"]
                    for k in melding.get("tool_calls") or []:
                        f = k.get("function", {})
                        args = f.get("arguments") or {}
                        if isinstance(args, str):
                            args = json.loads(args or "{}")
                        kall.append(Verktoykall(id=k.get("id") or uuid.uuid4().hex, navn=f.get("name", ""), argumenter=args))
        yield Tur(tekst=tekst, verktoykall=kall)


def lag_sprakmodell(leverandor: Optional[str] = None, modell: Optional[str] = None) -> Sprakmodell:
    leverandor = (leverandor or os.getenv("LLM_PROVIDER") or "ollama").strip().lower()
    if leverandor == "anthropic":
        return AnthropicModell(modell)
    if leverandor == "ollama":
        return OllamaModell(modell)
    raise ValueError(f"Ukjent LLM_PROVIDER: {leverandor!r}. Bruk 'ollama' eller 'anthropic'.")
