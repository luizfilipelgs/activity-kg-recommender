#!/usr/bin/env bash
# Exporta o grafo atual (com as inferências) para export/grafo.cypher (APOC) e export/grafo.dump (neo4j-admin).
# Uso: scripts/exportar_grafo.sh   (com o compose de pé; o Neo4j é parado por alguns segundos para o dump)
set -euo pipefail
cd "$(dirname "$0")/.."
SENHA="${NEO4J_PASSWORD:-$(grep -s '^NEO4J_PASSWORD=' .env | cut -d= -f2 || true)}"
SENHA="${SENHA:-senha-kg-2026}"
mkdir -p export

echo "1/2 export em Cypher (apoc.export.cypher.all em stream → export/grafo.cypher)"
# Em stream, pelo driver do container da API: o usuário do Neo4j não escreve na pasta export/ do host.
docker compose exec -T api python - > export/grafo.cypher <<'PY'
from app import db
q = ("CALL apoc.export.cypher.all(null, {stream: true, format: 'cypher-shell', "
     "useOptimizations: {type: 'UNWIND_BATCH', unwindBatchSize: 500}}) "
     "YIELD cypherStatements RETURN cypherStatements")
with db.driver().session() as s:
    for r in s.run(q):
        print(r["cypherStatements"], end="")
db.fechar()
PY
wc -l export/grafo.cypher

echo "2/2 dump (neo4j-admin database dump → export/grafo.dump)"
docker compose stop neo4j
docker compose run --rm --no-deps -T -v "$PWD/export:/dumps" --entrypoint sh neo4j -c \
  "neo4j-admin database dump neo4j --to-path=/dumps --overwrite-destination=true && chown $(id -u):$(id -g) /dumps/neo4j.dump"
mv -f export/neo4j.dump export/grafo.dump
docker compose start neo4j
docker compose restart api   # reconecta o driver da API
ls -lh export/
