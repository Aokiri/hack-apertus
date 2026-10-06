FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app

# src/ holds the apertus_rt harness + the repro/ modules + requirements (populated in the code-move step).
COPY . /app
RUN pip install --no-cache-dir -r src/requirements.txt \
    && pip install --no-cache-dir -e src

# datasets streaming cache + any regenerated spans go to a gitignored tmp path, never committed.
ENV HF_HOME=/tmp/hf REPRO_TMP=/tmp/repro
ENTRYPOINT ["bash", "entrypoint.sh"]
