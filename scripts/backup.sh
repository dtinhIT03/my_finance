#!/usr/bin/env bash
set -euo pipefail

DB_PATH="${1:-data/app.db}"
BACKUP_DIR="${2:-data/backups}"

mkdir -p "$BACKUP_DIR"

if [[ ! -f "$DB_PATH" ]]; then
  echo "Database not found at $DB_PATH" >&2
  exit 1
fi

TIMESTAMP="$(date +%Y%m%d-%H%M%S)"
BACKUP_FILE="$BACKUP_DIR/app-$TIMESTAMP.sqlite3"

sqlite3 "$DB_PATH" ".backup '$BACKUP_FILE'"
echo "Backup created at $BACKUP_FILE"
