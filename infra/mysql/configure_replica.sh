#!/bin/bash
set -euo pipefail

if [[ ! "$MYSQL_REPLICATION_USER" =~ ^[A-Za-z0-9_]+$ ]]; then
    echo "MYSQL_REPLICATION_USER must contain only letters, digits, or underscores" >&2
    exit 1
fi

source_ready=0
for attempt in $(seq 1 90); do
    if MYSQL_PWD="$MYSQL_SOURCE_ROOT_PASSWORD" mysql --protocol=tcp --connect-timeout=3 --host="$MYSQL_SOURCE_HOST" --user=root --batch --skip-column-names -e "SELECT COUNT(*) = 1 FROM mysql.user WHERE User='$MYSQL_REPLICATION_USER' AND Host='%'" 2>/dev/null | grep -qx 1; then
        source_ready=1
        break
    fi
    sleep 2
done
if [[ "$source_ready" != "1" ]]; then
    echo "MySQL source $MYSQL_SOURCE_HOST did not accept a TCP connection during standby initialization" >&2
    exit 1
fi

MYSQL_PWD="$MYSQL_SOURCE_ROOT_PASSWORD" mysqldump --single-transaction --set-gtid-purged=ON --databases "$MYSQL_DATABASE" --host="$MYSQL_SOURCE_HOST" --user=root | MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql --protocol=socket --user=root
escaped_password="${MYSQL_REPLICATION_PASSWORD//\'/\'\'}"
mysql --protocol=socket -uroot -p"$MYSQL_ROOT_PASSWORD" -e "CHANGE REPLICATION SOURCE TO SOURCE_HOST='$MYSQL_SOURCE_HOST', SOURCE_PORT=3306, SOURCE_USER='$MYSQL_REPLICATION_USER', SOURCE_PASSWORD='$escaped_password', SOURCE_AUTO_POSITION=1, GET_SOURCE_PUBLIC_KEY=1"
mysql --protocol=socket -uroot -p"$MYSQL_ROOT_PASSWORD" -e "START REPLICA"
mysql --protocol=socket -uroot -p"$MYSQL_ROOT_PASSWORD" -e "SET PERSIST read_only = ON; SET PERSIST super_read_only = ON"
