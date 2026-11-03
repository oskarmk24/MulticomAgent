# Mission: Teknologiforståelse for Multicom Kjøpsveileder

## Why
Kunne forklare og forsvare arkitekturen, teknologivalgene og samspillet i løsningen overfor kolleger, tekniske ledere eller Multicom med trygghet og autoritet. Tette gapet mellom å bygge med agentisk koding og å forstå den faktiske programvarearkitekturen i dybden.

## Success looks like
- Forklare med egne ord hvorfor systemet er bygget som en tilstandsmaskin (`StateGraph` i LangGraph) og hvordan tilstanden flyter mellom nodene.
- Gjøre rede for hvorfor maskinvarevalidering er 100 % deterministisk Python-logikk (ADR-0001) i stedet for å la språkmodellen gjette.
- Forklare hvordan verktøykall (tool calling) fungerer under panseret når en lokal modell som Gemma kalles via Ollama.
- Kunne tegne og forklare hele samspillet fra nettleseren (Streamlit) til bakenden, tilstandsminnet (`MemorySaver`) og produktdatabasen.

## Constraints
- Brukeren har bygget applikasjoner med KI-agenter i flere år, men mangler tradisjonell bakgrunn fra mange år med manuell koding. Forklaringer må derfor fokusere på prinsipper, mekanismer og årsakssammenhenger fremfor uforklart akademisk sjargong.

## Out of scope
- Trening av egne nevrale nettverk eller dyp matematikk bak transformer-vekter. Fokus er på systemarkitektur, integrasjonsmønstre og agent-tilstander.
