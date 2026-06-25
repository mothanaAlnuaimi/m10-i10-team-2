#!/usr/bin/env bash
set -euo pipefail

MSYS_NO_PATHCONV=1 docker compose exec -T api python /app/api/seed_weaviate.py

echo "✅ Weaviate seeded successfully."
