# Hele kjøpsveilederen i ett bilde: backend (port 8787), testsidene (port 5173) og produktdataene.
#
# Bygg (fra prosjektmappen, med data_test.json på plass):
#   docker build -t multicom-kjopsveileder .
# Kjør:
#   docker run --rm -p 127.0.0.1:5173:5173 -p 127.0.0.1:8787:8787 -e ANTHROPIC_API_KEY=sk-ant-... multicom-kjopsveileder
#
# Bildet inneholder de ekte produktdataene fra multicom.no. Del det bare i prosjektgruppen,
# som data_test.json, og aldri i et offentlig register (avtalen med Multicom). API-nøkler bygges
# aldri inn: .env holdes utenfor av .dockerignore, nøkkelen gis med -e når containeren startes.

# Node-bilde med Python lagt til: testsidene trenger Vite sin utviklingsserver, backend trenger Python.
FROM node:22-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 python3-venv \
 && rm -rf /var/lib/apt/lists/* \
 && python3 -m venv /opt/venv
# Ollama kjører på maskinen, utenfor containeren.
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    OLLAMA_BASE_URL=http://host.docker.internal:11434
WORKDIR /app

# Pakkene først, så et nytt bygg etter kodeendringer slipper å laste dem ned igjen.
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY widget/package.json widget/package-lock.json widget/
RUN cd widget && npm ci --no-audit --no-fund

COPY backend backend
COPY widget widget
COPY assets assets
# data_test.json tas med hvis den finnes. Uten den bruker bildet de oppdiktede demoproduktene.
COPY docker/start.sh data_test.jso[n] ./

EXPOSE 5173 8787
CMD ["sh", "/app/start.sh"]
