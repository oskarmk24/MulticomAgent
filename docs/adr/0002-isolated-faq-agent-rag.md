# Isolert FAQ-agent med RAG for kjøpsvilkår

Kjøpsveilederen skal kunne svare på spørsmål om frakt, retur og kjøpsvilkår uten å overbelaste Dialog-agentens instruksjonsvindu eller risikere at generell butikktekst forstyrrer maskinvarevalideringen. Vi besluttet å implementere en dedikert FAQ-agent som en isolert sub-agent i LangGraph med et eget vilkårsoppslag (vektorbasert RAG). Dialog-agenten ruter henvendelser om vilkår dit, slik at domenekunnskap om handel og logistikk forblir strengt adskilt fra maskinvarelogikken.
