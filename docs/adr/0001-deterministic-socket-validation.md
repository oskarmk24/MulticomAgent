# Deterministisk socket-validering i spesialist-verktøy

Kjøpsveilederen må garantere at maskinvarekompatibilitet (f.eks. sokkelkompatibilitet mellom prosessor og hovedkort) er 100 % pålitelig for å unngå feilkjøp. Vi besluttet at kompatibilitetssjekken (opprinnelig `check_compatibility`, i dag sokkelregelen i `check_build_compatibility`, se ADR 0003) skal utføre en ren Python-sammenligning av normaliserte socket-strenger i stedet for å overlate kompatibilitetsvurderingen til LLM-resonnering. Dette eliminerer risikoen for modellhallusinasjoner på fysiske maskinvarespesifikasjoner.
