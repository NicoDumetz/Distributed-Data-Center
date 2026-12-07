#!/bin/bash
set -euo pipefail

MYSQL_PWD="$MYSQL_SOURCE_ROOT_PASSWORD" mysqldump --single-transaction --set-gtid-purged=ON --databases "$MYSQL_DATABASE" --host="$MYSQL_SOURCE_HOST" --user=root | MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql --protocol=socket --user=root
escaped_password="${MYSQL_REPLICATION_PASSWORD//\'/\'\'}"
mysql --protocol=socket -uroot -p"$MYSQL_ROOT_PASSWORD" <<SQL
CHANGE REPLICATION SOURCE TO SOURCE_HOST='$MYSQL_SOURCE_HOST', SOURCE_PORT=3306, SOURCE_USER='$MYSQL_REPLICATION_USER', SOURCE_PASSWORD='$escaped_password', SOURCE_AUTO_POSITION=1, GET_SOURCE_PUBLIC_KEY=1;
START REPLICA;
SET GLOBAL read_only = ON;
SET GLOBAL super_read_only = ON;
SQL
