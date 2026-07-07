#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$APP_DIR"

./scripts/backup.sh
git pull --ff-only
docker compose build
docker compose run --rm app uv run alembic upgrade head
docker compose up -d

python3 - <<'PY'
import sys
import time
from urllib.request import urlopen

url = "http://127.0.0.1:8000/health"
for _ in range(10):
    try:
        with urlopen(url, timeout=2) as response:
            if response.read().decode().strip() == "ok":
                print("Health check passed")
                sys.exit(0)
    except Exception:
        time.sleep(2)

print("Health check failed", file=sys.stderr)
sys.exit(1)
PY
