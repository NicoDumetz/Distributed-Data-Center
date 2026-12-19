#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/front"
VENV_DIR="$BACKEND_DIR/.venv"
STACK_PID_FILE="$ROOT_DIR/.dev-stack.pid"
MODE="${1:-all}"

usage() {
    echo "Usage: ./dev.sh [all|db|hdfs|dbms3|standby|backend|front|manager|stop|reset|status]"
    echo "       ./dev.sh dc2 [start|status|stop]  (default: start)"
}

compose() {
    local -a compose_command=(docker compose -f "$ROOT_DIR/infra/compose.yaml")
    if [[ -f "$ROOT_DIR/.env" ]]; then
        compose_command+=(--env-file "$ROOT_DIR/.env")
    fi
    "${compose_command[@]}" "$@"
}

compose_dc2() {
    local -a command=(docker compose --project-name dc2 -f "$ROOT_DIR/infra/compose.dc2.yaml")
    if [[ -f "$ROOT_DIR/.env" ]]; then
        command+=(--env-file "$ROOT_DIR/.env")
    fi
    "${command[@]}" "$@"
}

manage_dc2() {
    case "${1:-start}" in
        status) compose_dc2 ps --all; return ;;
        stop) compose_dc2 down; return ;;
        start) ;;
        *) usage >&2; return 2 ;;
    esac

    echo "[1/3] Démarrage des cinq services de DC2..."
    if ! compose_dc2 up -d --wait --wait-timeout 180; then
        echo "DC2 NON PRÊT — échec du démarrage. Vérifie ./dev.sh dc2 status" >&2
        return 1
    fi

    echo "[2/3] Vérification des connexions MySQL..."
    local db address
    for db in dbms1 dbms2; do
        if ! compose_dc2 exec -T "$db" sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql --connect-timeout=5 -h 127.0.0.1 -uroot "$MYSQL_DATABASE" -e "SELECT 1" >/dev/null'; then
            echo "DC2 NON PRÊT — connexion MySQL impossible sur $db. Vérifie la base et les identifiants DC2 dans .env." >&2
            return 1
        fi
        echo "  [OK] $db répond aux requêtes SQL"
    done

    # Compose sees running DataNodes before HDFS registers them.
    echo "[3/3] Vérification du NameNode et des deux DataNodes..."
    address="$(compose_dc2 port namenode 9870)"
    python3 -u - "$address" <<'PY'
import json
import sys
import time
from urllib.request import urlopen

base = "http://" + sys.argv[1]
deadline = time.monotonic() + 120
previous = None
while time.monotonic() < deadline:
    try:
        with urlopen(base + "/jmx?qry=Hadoop%3Aservice%3DNameNode%2Cname%3DNameNodeInfo", timeout=3) as response:
            info = json.load(response)["beans"][0]
        nodes = json.loads(info["LiveNodes"])
        active = sum(node.get("adminState") == "In Service" for node in nodes.values())
        safe_mode = info["Safemode"].strip().lower() not in ("", "off", "safe mode is off")
        if active == 2 and not safe_mode:
            print(f"  [OK] NameNode accessible sur {base}")
            print("\nDC2 PRÊT — 2/2 MySQL · 2/2 DataNodes en service · HDFS hors mode sécurisé")
            print("DC2 reste actif en arrière-plan. Aucune migration lancée.")
            break
        message = f"{active}/2 DataNodes en service" + (" · HDFS en mode sécurisé" if safe_mode else "")
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
        message = "En attente des informations du NameNode"
    if message != previous:
        print(f"  {message}...")
        previous = message
    time.sleep(1)
else:
    sys.exit("DC2 NON PRÊT — HDFS indisponible après 120 s. Vérifie ./dev.sh dc2 status")
PY
}

compose_manager() {
    local -a compose_command=(docker compose -f "$ROOT_DIR/infra/compose.yaml" --profile cluster-management --profile dbms-expansion --profile dbms-standby)
    if [[ -f "$ROOT_DIR/.env" ]]; then
        compose_command+=(--env-file "$ROOT_DIR/.env")
    fi
    "${compose_command[@]}" "$@"
}

check_ports() {
    compose_manager config --format json | python3 -c '
import json
import socket
import sys

services = json.load(sys.stdin)["services"]
env_keys = {"dbms1": "DBMS1_PORT", "dbms2": "DBMS2_PORT", "dbms3": "DBMS3_PORT", "dbms1-standby": "DBMS1_STANDBY_PORT", "dbms2-standby": "DBMS2_STANDBY_PORT", "docker-manager": "DOCKER_MANAGER_PORT"}
name_node_ports = {9870: "HDFS_WEB_PORT", 8020: "HDFS_RPC_PORT"}
data_node_ports = {"datanode1": "HDFS_DATANODE1_PORT", "datanode2": "HDFS_DATANODE2_PORT"}
for service_name in sys.argv[1:]:
    for port_config in services[service_name].get("ports", []):
        port = int(port_config["published"])
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
                listener.bind(("0.0.0.0", port))
        except OSError:
            env_key = env_keys.get(service_name, data_node_ports.get(service_name, name_node_ports.get(port, "HDFS_WEB_PORT")))
            print(f"Port {port} for {service_name} is already in use. Change {env_key} in .env or stop the process using it.", file=sys.stderr)
            sys.exit(1)
'
}

start_db() {
    check_ports dbms1 dbms2
    compose up -d dbms1 dbms2
}

start_hdfs() {
    check_ports namenode datanode1 datanode2
    compose up -d namenode datanode1 datanode2
}

startExpansionDbms() {
    check_ports dbms3
    compose_manager up -d --wait dbms3
}

startStandbys() {
    check_ports dbms1-standby dbms2-standby
    compose_manager up -d --wait dbms1-standby dbms2-standby
}

start_manager() {
    if [[ ! -f "$ROOT_DIR/.env" ]] || ! grep -Eq '^DOCKER_MANAGER_TOKEN=.{32,}$' "$ROOT_DIR/.env"; then
        echo "Set a random DOCKER_MANAGER_TOKEN (at least 32 characters) in .env first; generate one with 'openssl rand -hex 32'." >&2
        return 1
    fi
    check_ports docker-manager
    compose_manager up -d --build --wait docker-manager
}

is_stack_running() {
    [[ -f "$STACK_PID_FILE" ]] || return 1
    local stack_pid stack_command
    stack_pid="$(cat "$STACK_PID_FILE")"
    [[ "$stack_pid" =~ ^[0-9]+$ ]] || return 1
    kill -0 "$stack_pid" 2>/dev/null || return 1
    stack_command="$(ps -p "$stack_pid" -o command= 2>/dev/null || true)"
    [[ "$stack_command" == *"dev.sh all"* ]]
}

stop_managed_datanodes() {
    local project_name network_name container_ids
    project_name="$(compose config --format json | python3 -c 'import json, sys; print(json.load(sys.stdin).get("name", "infra"))')"
    network_name="${project_name}_default"
    container_ids="$(docker ps -q --filter "network=$network_name" --filter label=mini-pacs.datanode)"
    if [[ -z "$container_ids" ]]; then
        return 0
    fi

    echo "Force-stopping dynamically managed DataNodes on $network_name (no HDFS decommission; containers and volumes are preserved)."
    while IFS= read -r container_id; do
        [[ -z "$container_id" ]] || docker stop "$container_id"
    done <<< "$container_ids"
}

stop_all() {
    stop_managed_datanodes
    if is_stack_running; then
        local stack_pid
        stack_pid="$(cat "$STACK_PID_FILE")"
        echo "Stopping development services..."
        kill -TERM "$stack_pid"
        for _ in {1..30}; do
            is_stack_running || return 0
            sleep 1
        done
        echo "The development launcher did not stop in time." >&2
        return 1
    fi

    rm -f "$STACK_PID_FILE"
    compose_manager down
}

reset_all() {
    local confirmation
    if [[ ! -f "$ROOT_DIR/.env" ]]; then
        echo "Create .env from .env.example and configure the admin credentials first." >&2
        return 1
    fi
    for setting in ADMIN_USERNAME ADMIN_PASSWORD AUTH_JWT_SECRET; do
        if ! grep -Eq "^${setting}=.+$" "$ROOT_DIR/.env"; then
            echo "Set a non-empty ${setting} in .env before resetting." >&2
            return 1
        fi
    done

    echo "WARNING: this deletes the MySQL and HDFS Docker volumes and all data stored in them."
    read -r -p "Type RESET to continue: " confirmation
    if [[ "$confirmation" != "RESET" ]]; then
        echo "Reset cancelled."
        return 1
    fi

    if is_stack_running; then
        stop_all
    else
        stop_managed_datanodes
    fi
    compose_manager down --volumes --remove-orphans
    compose up -d --wait

    if [[ ! -x "$VENV_DIR/bin/python" ]]; then
        python3 -m venv "$VENV_DIR"
    fi
    "$VENV_DIR/bin/python" -m pip install -r "$BACKEND_DIR/requirements.txt"
    cd "$ROOT_DIR"
    "$VENV_DIR/bin/python" -m alembic -c alembic.ini upgrade head
    "$VENV_DIR/bin/python" -m backend.cli create-admin --from-env
    echo "Reset complete. Databases and HDFS are running; start the API with './dev.sh backend'."
}

start_backend() {
    if [[ ! -x "$VENV_DIR/bin/python" ]]; then
        python3 -m venv "$VENV_DIR"
    fi

    "$VENV_DIR/bin/python" -m pip install -r "$BACKEND_DIR/requirements.txt"
    cd "$ROOT_DIR"
    "$VENV_DIR/bin/python" -m backend.cli ensure-admin
    "$VENV_DIR/bin/python" -m uvicorn backend.main:app --reload
}

start_front() {
    if [[ ! -d "$FRONTEND_DIR/node_modules" ]]; then
        (cd "$FRONTEND_DIR" && npm install)
    fi

    cd "$FRONTEND_DIR"
    npm run dev
}

start_all() {
    if is_stack_running; then
        echo "The development stack is already running. Use './dev.sh stop' to stop it." >&2
        return 1
    fi
    check_ports dbms1 dbms2 namenode datanode1 datanode2 docker-manager
    rm -f "$STACK_PID_FILE"
    printf '%s\n' "$$" > "$STACK_PID_FILE"

    BACKEND_PID=""
    FRONTEND_PID=""

    cleanup_all() {
        trap - INT TERM EXIT
        if [[ -n "$BACKEND_PID" ]]; then
            kill "$BACKEND_PID" 2>/dev/null || true
        fi
        if [[ -n "$FRONTEND_PID" ]]; then
            kill "$FRONTEND_PID" 2>/dev/null || true
        fi
        if [[ -n "$BACKEND_PID" ]]; then
            wait "$BACKEND_PID" 2>/dev/null || true
        fi
        if [[ -n "$FRONTEND_PID" ]]; then
            wait "$FRONTEND_PID" 2>/dev/null || true
        fi
        stop_managed_datanodes || true
        compose_manager down
        rm -f "$STACK_PID_FILE"
    }

    trap cleanup_all EXIT
    trap 'exit 130' INT TERM

    compose up -d
    # Keep the local replica ready for registration from Live Architecture.
    if grep -Eq '^DBMS3_HOST=(localhost|127[.]0[.]0[.]1)$' "$ROOT_DIR/.env" && grep -Eq '^DBMS3_ROOT_PASSWORD=.+' "$ROOT_DIR/.env"; then
        compose_manager up -d dbms3 || echo "DBMS3 unavailable. Start it later with ./dev.sh dbms3." >&2
    fi
    start_manager

    if [[ ! -x "$VENV_DIR/bin/python" ]]; then
        python3 -m venv "$VENV_DIR"
    fi
    "$VENV_DIR/bin/python" -m pip install -r "$BACKEND_DIR/requirements.txt"
    cd "$ROOT_DIR"
    "$VENV_DIR/bin/python" -m backend.cli ensure-admin

    if [[ ! -d "$FRONTEND_DIR/node_modules" ]]; then
        (cd "$FRONTEND_DIR" && npm install)
    fi

    "$VENV_DIR/bin/python" -m uvicorn backend.main:app --reload &
    BACKEND_PID=$!
    (cd "$FRONTEND_DIR" && exec npm run dev) &
    FRONTEND_PID=$!

    echo "Backend: http://127.0.0.1:8000"
    echo "Frontend: see the Vite URL printed below"
    wait "$BACKEND_PID" "$FRONTEND_PID"
}

cd "$ROOT_DIR"
case "$MODE" in
    all) start_all ;;
    dc2) manage_dc2 "${2:-start}" ;;
    db) start_db ;;
    hdfs) start_hdfs ;;
    dbms3) startExpansionDbms ;;
    standby) startStandbys ;;
    backend) start_backend ;;
    front) start_front ;;
    manager) start_manager ;;
    status) compose_manager ps ;;
    stop) stop_all ;;
    reset) reset_all ;;
    -h|--help) usage ;;
    *) usage >&2; exit 2 ;;
esac
