import type { Hendelse, Kontekst, Tidligere, VertConfig } from "./typer";
import { testsvar } from "./mock/testsvar";

/**
 * The one seam between the widget and the agents.
 * Without `config.api` the answers are made-up test answers; with it, the widget reads the
 * same events from the backend (backend/) as a server-sent event stream.
 */
export function hentSvar(
  melding: string | null,
  kontekst: Kontekst,
  historikk: Tidligere[],
  config: VertConfig,
  signal?: AbortSignal,
): AsyncGenerator<Hendelse> {
  if (!config.api) return testsvar(melding, kontekst, signal);
  return fraBackend(config.api, melding, kontekst, historikk, signal);
}

export const brukerTestsvar = (config: VertConfig) => !config.api;

async function* fraBackend(
  api: string,
  melding: string | null,
  kontekst: Kontekst,
  historikk: Tidligere[],
  signal?: AbortSignal,
): AsyncGenerator<Hendelse> {
  const svar = await fetch(`${api.replace(/\/$/, "")}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
    body: JSON.stringify({ melding, kontekst, historikk: historikk.slice(-20) }),
    signal,
  });
  if (!svar.ok || !svar.body) throw new Error(`Backend svarte ${svar.status}`);

  const leser = svar.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await leser.read();
    if (done) break;
    buffer += value;
    let slutt: number;
    while ((slutt = buffer.indexOf("\n\n")) !== -1) {
      const rad = buffer.slice(0, slutt);
      buffer = buffer.slice(slutt + 2);
      const data = rad
        .split("\n")
        .filter((l) => l.startsWith("data:"))
        .map((l) => l.slice(5).trim())
        .join("");
      if (data) yield JSON.parse(data) as Hendelse;
    }
  }
}
