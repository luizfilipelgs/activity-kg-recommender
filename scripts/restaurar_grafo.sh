#!/usr/bin/env bash
# Restaura export/grafo.dump no Neo4j do compose (substitui a base atual).
#   scripts/restaurar_grafo.sh            → a partir do dump (neo4j-admin database load)
#   scripts/restaurar_grafo.sh cypher     → a partir de export/grafo.cypher (cypher-shell), numa base vazia
set -euo pipefail
cd "$(dirname "$0")/.."
SENHA="${NEO4J_PASSWORD:-$(grep -s '^NEO4J_PASSWORD=' .env | cut -d= -f2 || true)}"
SENHA="${SENHA:-senha-kg-2026}"
if [ "${1:-dump}" = "cypher" ]; then
  # Esvazia a base e remove constraints/índices (o export recria os seus com CREATE CONSTRAINT).
  docker compose exec -T neo4j cypher-shell -u neo4j -p "$SENHA" "MATCH (n) CALL (n) { DETACH DELETE n } IN TRANSACTIONS"
  docker compose exec -T neo4j cypher-shell -u neo4j -p "$SENHA" "CALL apoc.schema.assert({}, {}, true)" >/dev/null
  docker compose exec -T neo4j cypher-shell -u neo4j -p "$SENHA" < export/grafo.cypher
else
  docker compose stop neo4j api
  docker compose run --rm --no-deps -T --entrypoint neo4j-admin neo4j \
    database load neo4j --from-stdin --overwrite-destination=true < export/grafo.dump
  docker compose start neo4j api
fi
echo "Restaurado."
