#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$ROOT_DIR/.env"
BACKUP_DIR="$ROOT_DIR/backups"
source "$ROOT_DIR/scripts/reset-confirmation.sh"

assume_yes=false
if [[ "${1:-}" == "--yes" && $# -eq 1 ]]; then
    assume_yes=true
elif [[ $# -ne 0 ]]; then
    echo "Usage: $0 [--yes]" >&2
    exit 2
fi

if [[ ! -f "$ENV_FILE" ]]; then
    echo "Missing .env. Copy .env.example and configure local MySQL settings first." >&2
    exit 1
fi

compose=(docker compose --env-file "$ENV_FILE" -f "$ROOT_DIR/infra/compose.yaml")
for service in dbms1 dbms2; do
    if ! "${compose[@]}" exec -T "$service" sh -c 'test -n "$MYSQL_DATABASE" && test -n "$MYSQL_ROOT_PASSWORD" && MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysqladmin -uroot ping --silent' >/dev/null; then
        echo "$service must be running and reachable before reset." >&2
        exit 1
    fi
done
dbms1_database="$("${compose[@]}" exec -T dbms1 sh -c 'printf %s "$MYSQL_DATABASE"')"
dbms2_database="$("${compose[@]}" exec -T dbms2 sh -c 'printf %s "$MYSQL_DATABASE"')"
if [[ -z "$dbms1_database" || "$dbms1_database" != "$dbms2_database" || ! "$dbms1_database" =~ ^[A-Za-z0-9_]+$ ]]; then
    echo "DBMS1 and DBMS2 must use the same simple MYSQL_DATABASE name." >&2
    exit 1
fi
DATABASE_NAME="$dbms1_database"
echo "This backs up and recreates only the configured application database on DBMS1 and DBMS2."
echo "Docker volumes and HDFS are left untouched."
if ! confirmDatabaseReset "$DATABASE_NAME" "$assume_yes"; then
    exit 1
fi

backup_path="$BACKUP_DIR/course-reset-$(date -u +%Y%m%dT%H%M%SZ)-$$"
mkdir -p "$backup_path"
for service in dbms1 dbms2; do
    "${compose[@]}" exec -T "$service" sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysqldump --single-transaction --routines --triggers -uroot "$MYSQL_DATABASE"' > "$backup_path/$service.sql"
    if [[ ! -s "$backup_path/$service.sql" ]]; then
        echo "Backup for $service is empty; refusing to reset either database." >&2
        exit 1
    fi
done
echo "Backups written to $backup_path"

for service in dbms1 dbms2; do
    "${compose[@]}" exec -T "$service" sh -c 'case "$MYSQL_DATABASE" in ""|*[!A-Za-z0-9_]*) exit 2;; esac; printf "DROP DATABASE IF EXISTS \`%s\`; CREATE DATABASE \`%s\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;\n" "$MYSQL_DATABASE" "$MYSQL_DATABASE" | MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot'
done

cd "$ROOT_DIR"
if [[ -x "$ROOT_DIR/backend/.venv/bin/python" ]]; then
    "$ROOT_DIR/backend/.venv/bin/python" -m alembic -c alembic.ini upgrade head
else
    python3 -m alembic -c alembic.ini upgrade head
fi
echo "Course schema initialized on DBMS1 and DBMS2. No application admin account was created."
