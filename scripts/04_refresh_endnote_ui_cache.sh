#!/bin/zsh
set -euo pipefail

DB="${1:-My EndNote Library copy.enl}"
DATA_DIR="${2:-My EndNote Library copy.Data}"
SDB_DIR="${DATA_DIR}/sdb"
SDB_FILE="${SDB_DIR}/sdb.eni"
BACKUP_FILE="${SDB_DIR}/sdb.eni.before_refresh"

mkdir -p "$SDB_DIR"

if [[ -f "$SDB_FILE" ]]; then
  cp -p "$SDB_FILE" "$BACKUP_FILE"
fi

cp -p "$DB" "$SDB_FILE"

echo "Refreshed:"
echo "  $SDB_FILE"
if [[ -f "$BACKUP_FILE" ]]; then
  echo "Backup:"
  echo "  $BACKUP_FILE"
fi
