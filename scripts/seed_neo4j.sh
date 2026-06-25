#!/usr/bin/env bash
set -euo pipefail

set -a
source .env
set +a

: "${NEO4J_USER:?NEO4J_USER not set (check .env)}"
: "${NEO4J_PASSWORD:?NEO4J_PASSWORD not set (check .env)}"

MSYS_NO_PATHCONV=1 docker compose exec -T neo4j cypher-shell -u "$NEO4J_USER" -p "$NEO4J_PASSWORD" < api/seed.cypher

echo "✅ Neo4j seeded successfully."
