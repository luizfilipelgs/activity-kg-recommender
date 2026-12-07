# Ambiente dos experimentos: Python + Java (HermiT, via Owlready2) + dependências da API e do gerador.
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends default-jre-headless \
    && rm -rf /var/lib/apt/lists/*
COPY api/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt owlready2==0.47 pyyaml==6.0.2
WORKDIR /repo
ENTRYPOINT ["python", "experimentos/rodar_experimentos.py"]
