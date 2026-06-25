#!/usr/bin/env bash
# Poll `docker compose ps` until all four services report healthy or
# until the 90s budget expires.
set -euo pipefail

SERVICES=("api" "web" "neo4j" "weaviate")
MAX_ITER=45
SLEEP_SECS=2

for ((i = 1; i <= MAX_ITER; i++)); do
  all_healthy=true
  for svc in "${SERVICES[@]}"; do
    status=$(docker compose ps --format json "$svc" 2>/dev/null \
      | grep -o '"Health":"[a-zA-Z]*"' | head -1 | cut -d'"' -f4)
    if [[ "$status" != "healthy" ]]; then
      all_healthy=false
      break
    fi
  done

  if $all_healthy; then
    echo "✅ All services healthy after $((i * SLEEP_SECS))s."
    exit 0
  fi

  sleep "$SLEEP_SECS"
done

echo "❌ Timed out after $((MAX_ITER * SLEEP_SECS))s waiting for services to become healthy."
docker compose ps
exit 1
