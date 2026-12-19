# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : test_standby_compose.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Monday December 07 2026
#
# ===========================================================================

import os
import secrets
import socket
import subprocess
import time
import pytest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ROOT / "infra" / "compose.yaml"


def freePort() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


@pytest.mark.integration
def testFreshStandbyComposeVolumeInitializesAndStartsReadOnlyReplica():
    if os.getenv("RUN_STANDBY_COMPOSE_TEST") != "1":
        pytest.skip("Set RUN_STANDBY_COMPOSE_TEST=1 to create a temporary isolated MySQL replication project")
    project = f"standby-test-{secrets.token_hex(5)}"
    password = secrets.token_urlsafe(24)
    environment = {**os.environ, "MYSQL_DATABASE": "standby_fixture", "DBMS1_ROOT_PASSWORD": password, "DBMS1_STANDBY_ROOT_PASSWORD": secrets.token_urlsafe(24), "MYSQL_REPLICATION_PASSWORD": secrets.token_urlsafe(24), "DBMS1_PORT": str(freePort()), "DBMS1_STANDBY_PORT": str(freePort())}
    command = ["docker", "compose", "--project-name", project, "--env-file", "/dev/null", "--profile", "dbms-standby", "-f", str(COMPOSE)]
    try:
        startup = subprocess.run([*command, "up", "-d", "--wait", "dbms1", "dbms1-standby"], check=False, env=environment, timeout=240, capture_output=True, text=True)
        if startup.returncode:
            logs = subprocess.run([*command, "logs", "--no-color", "dbms1", "dbms1-standby"], check=False, env=environment, timeout=30, capture_output=True, text=True)
            pytest.fail(f"Fresh standby Compose startup failed: {startup.stderr}\nContainer logs:\n{logs.stdout}\n{logs.stderr}")
        query = "MYSQL_PWD=\"$MYSQL_ROOT_PASSWORD\" mysql -uroot -Nse 'SELECT @@global.super_read_only, @@global.read_only' && MYSQL_PWD=\"$MYSQL_ROOT_PASSWORD\" mysql -uroot -e 'SHOW REPLICA STATUS\\G' | grep -q 'Source_Host: dbms1'"
        for _ in range(90):
            result = subprocess.run([*command, "exec", "-T", "dbms1-standby", "sh", "-c", query], check=False, env=environment, capture_output=True, text=True, timeout=10)
            if result.returncode == 0 and result.stdout.strip() == "1\t1":
                return
            time.sleep(2)
        logs = subprocess.run([*command, "logs", "--no-color", "dbms1", "dbms1-standby"], check=False, env=environment, capture_output=True, text=True, timeout=30)
        pytest.fail(f"Fresh standby did not become read-only and connected. Query stdout={result.stdout!r}, stderr={result.stderr!r}. Container logs:\n{logs.stdout}\n{logs.stderr}")
    finally:
        subprocess.run([*command, "down", "--volumes", "--remove-orphans"], check=False, env=environment, timeout=90, capture_output=True, text=True)


def testStandbyComposeDefersReadOnlyAndEnablesPublicKeyAuthentication():
    compose = COMPOSE.read_text(encoding="utf-8")
    assert "--read-only=ON" not in compose and "--super-read-only=ON" not in compose
    script = (ROOT / "infra" / "mysql" / "configure_replica.sh").read_text(encoding="utf-8")
    assert "GET_SOURCE_PUBLIC_KEY=1" in script
    assert script.index("START REPLICA") < script.index("SET PERSIST super_read_only = ON")
    assert os.access(ROOT / "infra" / "mysql" / "configure_replica.sh", os.X_OK)
