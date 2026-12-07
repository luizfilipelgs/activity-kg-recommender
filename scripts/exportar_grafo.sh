#!/usr/bin/env bash
# Exporta o grafo atual (com as inferências) para export/grafo.cypher (APOC) e export/grafo.dump (neo4j-admin).
# Uso: scripts/exportar_grafo.sh   (com o compose de pé; o Neo4j é parado por alguns segundos para o dump)
set -euo pipefail
cd "$(dirname "$0")/.."
SENHA="${NEO4J_PASSWORD:-$(grep -s '^NEO4J_PASSWORD=' .env | cut -d= -f2 || true)}"
SENHA="${SENHA:-senha-kg-2026}"
mkdir -p export

echo "1/2 export em Cypher (apoc.export.cypher.all → export/grafo.cypher)"
docker compose exec -T neo4j cypher-shell -u neo4j -p "$SENHA" \
  "CALL apoc.export.cypher.all('grafo.cypher', {format:'cypher-shell', useOptimizations:{type:'UNWIND_BATCH', unwindBatchSize:500}}) YIELD nodes, relationships RETURN nodes, relationships"

echo "2/2 dump (neo4j-admin database dump → export/grafo.dump)"
docker compose stop neo4j
docker compose run --rm --no-deps -T -v "$PWD/export:/dumps" --entrypoint neo4j-admin neo4j \
  database dump neo4j --to-path=/dumps --overwrite-destination=true
mv -f export/neo4j.dump export/grafo.dump
docker compose start neo4j
ls -lh export/
