#!/bin/bash
set -euo pipefail

if [[ ! "$MYSQL_REPLICATION_USER" =~ ^[A-Za-z0-9_]+$ ]]; then
    echo "MYSQL_REPLICATION_USER must contain only letters, digits, or underscores" >&2
    exit 1
fi
escaped_password="${MYSQL_REPLICATION_PASSWORD//\'/\'\'}"
mysql --protocol=socket -uroot -p"$MYSQL_ROOT_PASSWORD" <<SQL
CREATE USER IF NOT EXISTS '$MYSQL_REPLICATION_USER'@'%' IDENTIFIED BY '$escaped_password';
ALTER USER '$MYSQL_REPLICATION_USER'@'%' IDENTIFIED BY '$escaped_password';
GRANT REPLICATION SLAVE, REPLICATION CLIENT ON *.* TO '$MYSQL_REPLICATION_USER'@'%';
SQL
