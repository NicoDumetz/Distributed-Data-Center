# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : cluster.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import logging
import threading
import time
import uuid

from backend.core.config import loadSettings
from backend.core.errors import InvalidRequest, ServiceUnavailable
from backend.db.sharding import DatabaseFragment
from backend.schemas.operations import ClusterOperationResponse, ClusterOverviewResponse, ContainerObservation, InfrastructureService, ServiceObservation
from backend.services import docker_manager
from backend.services.audit import recordAudit
from backend.services.health import checkDatabase
from backend.storage import storage

logger = logging.getLogger(__name__)
_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="cluster-admin")
_lock = threading.Lock()
_operations: dict[str, ClusterOperationResponse] = {}
_busy = False


def now() -> datetime:
    return datetime.now(timezone.utc)


def observations() -> tuple[dict[str, dict], dict[str, dict]]:
    try:
        containers = docker_manager.listContainers().get("containers", [])
        by_name = {item.get("service_id", ""): item for item in containers}
        return by_name, {"status": "ok"}
    except ServiceUnavailable:
        return {}, {"status": "unavailable"}


def containerModel(item: dict | None, status: str = "unavailable") -> ContainerObservation:
    return ContainerObservation(**item) if item else ContainerObservation(status=status)


def collectClusterOverview() -> ClusterOverviewResponse:
    collected = now()
    container_by_name, manager_status = observations()
    try:
        hdfs_checked, nodes = storage.readDataNodeSnapshot()
        node_map = {str(item["name"]).split(":", 1)[0]: item for item in nodes}
        nn = storage.nameNodeMetrics()
        nn_health = ServiceObservation(status="ok", source="NameNode JMX", observed_at=hdfs_checked)
    except Exception as error:
        logger.warning("HDFS cluster overview unavailable: %s", type(error).__name__)
        node_map, nn = {}, {}
        nn_health = ServiceObservation(status="unavailable", source="NameNode JMX")
    services = [InfrastructureService(service_id="backend", role="FastAPI application", hostname=None, health=ServiceObservation(status="ok", source="current API process", observed_at=collected), container=containerModel(container_by_name.get("backend")), metrics=ServiceObservation(status="unavailable", source="application process metrics"))]
    services.append(InfrastructureService(service_id="docker-manager", role="Docker manager", hostname="docker-manager", health=ServiceObservation(status=manager_status["status"], source="Docker Engine API", observed_at=collected if manager_status["status"] == "ok" else None), container=containerModel(container_by_name.get("docker-manager")), metrics=ServiceObservation(status="unavailable", source="Docker manager process metrics")))
    services.append(InfrastructureService(service_id="namenode", role="HDFS NameNode", hostname="namenode", health=nn_health, container=containerModel(container_by_name.get("namenode")), metrics=ServiceObservation(status=str(nn.get("status", "unavailable")), source="NameNode JMX", observed_at=nn.get("observed_at"), details={key: value for key, value in nn.items() if key not in {"status", "observed_at"}})))
    try:
        known = docker_manager.listManagedNodes().get("nodes", {})
    except ServiceUnavailable:
        known = {}
    node_ids = set(node_map) | set(known)
    for node_id in sorted(node_ids):
        hadoop = node_map.get(node_id, {})
        metrics = hadoop.get("hadoop_metrics", {})
        services.append(InfrastructureService(service_id=node_id, role="HDFS DataNode", hostname=node_id, health=ServiceObservation(status="ok" if hadoop.get("available") else "unavailable", source="NameNode JMX", observed_at=hdfs_checked if node_map else None, details={"admin_state": hadoop.get("state"), "last_heartbeat_seconds": hadoop.get("last_heartbeat_seconds"), "last_block_report": hadoop.get("last_block_report"), "block_count": hadoop.get("block_count")} ), container=containerModel(container_by_name.get(node_id), str(known.get(node_id, {}).get("state", "unavailable"))), metrics=ServiceObservation(status=str(metrics.get("status", "unavailable")), source="DataNode JMX", observed_at=metrics.get("observed_at"), details={key: value for key, value in metrics.items() if key not in {"status", "observed_at", "error_type"}})))
    for fragment, name in ((DatabaseFragment.DBMS1, "dbms1"), (DatabaseFragment.DBMS2, "dbms2")):
        health = checkDatabase(fragment)["status"]
        services.append(InfrastructureService(service_id=name, role="MySQL clinical fragment", hostname=name, health=ServiceObservation(status=health, source="SQL SELECT 1", observed_at=collected), container=containerModel(container_by_name.get(name)), metrics=ServiceObservation(status="unavailable", source="MySQL server status metrics")))
    return ClusterOverviewResponse(status="ok" if all(service.health.status == "ok" for service in services) and manager_status["status"] == "ok" else "degraded", collected_at=collected, services=services)


def updateOperation(operation_id: str, **changes) -> None:
    current = _operations[operation_id]
    _operations[operation_id] = current.model_copy(update={**changes, "updated_at": now()})


def currentNodes() -> tuple[dict[str, dict], dict[str, dict]]:
    _, nodes = storage.readDataNodeSnapshot(include_metrics=False)
    hadoop = {str(item["name"]).split(":", 1)[0]: item for item in nodes}
    manager = docker_manager.listManagedNodes().get("nodes", {})
    return hadoop, manager


def waitFor(predicate, node_id: str) -> dict:
    settings = loadSettings()
    deadline = time.monotonic() + settings.cluster_operation_timeout_seconds
    last = {}
    while time.monotonic() < deadline:
        try:
            hadoop, _ = currentNodes()
            last = hadoop.get(node_id, {})
            if predicate(last):
                return last
        except Exception:
            pass
        time.sleep(settings.cluster_operation_poll_seconds)
    raise TimeoutError("NameNode did not confirm the requested DataNode state")


def runOperation(operation_id: str, user_id: int, action: str, node_id: str) -> None:
    global _busy
    result = "FAILURE"
    try:
        updateOperation(operation_id, status="running", progress="Waiting for NameNode confirmation")
        if action == "add":
            docker_manager.startNode(node_id, operation_id)
            node = waitFor(lambda item: item.get("available") is True, node_id)
        elif action == "decommission":
            docker_manager.excludeNode(node_id, True, operation_id)
            updateOperation(operation_id, progress="Waiting for safe decommission and replication")
            node = waitFor(lambda item: item.get("state") == "Decommissioned", node_id)
            settings = loadSettings()
            metrics = storage.nameNodeMetrics()
            hadoop, _ = currentNodes()
            in_service = sum(item.get("state") == "In Service" and item.get("available") for item in hadoop.values())
            if in_service < settings.hdfs_replication_factor or metrics.get("missing_blocks") != 0 or metrics.get("under_replicated_blocks") != 0:
                raise InvalidRequest("HDFS cannot preserve the configured replication factor")
            docker_manager.stopNode(node_id, operation_id)
        else:
            docker_manager.excludeNode(node_id, False, operation_id)
            docker_manager.startNode(node_id, operation_id)
            node = waitFor(lambda item: item.get("state") == "In Service" and item.get("available") is True, node_id)
        result = "SUCCESS"
        updateOperation(operation_id, status="completed", progress="Confirmed by NameNode", result={"state": str(node.get("state", "In Service")), "available": bool(node.get("available"))})
    except InvalidRequest as error:
        if action == "decommission":
            try:
                docker_manager.excludeNode(node_id, False, operation_id)
            except Exception:
                logger.exception("Could not restore DataNode service after a refused decommission")
        updateOperation(operation_id, status="refused", progress="Safety precondition failed", error=str(error))
    except Exception as error:
        logger.warning("Cluster operation %s failed: %s", action, type(error).__name__)
        if action == "decommission":
            try:
                docker_manager.excludeNode(node_id, False, operation_id)
            except Exception:
                logger.exception("Could not roll back DataNode exclusion")
        updateOperation(operation_id, status="failed", progress="Operation did not complete", error="The cluster manager or NameNode did not confirm the operation")
    finally:
        recordAudit(user_id, f"cluster.datanode.{action}", "hdfs_cluster", sha256(node_id.encode()).hexdigest(), result, {"result": result.lower(), "operation": action, "node_id": node_id})
        try:
            docker_manager.releaseOperation(operation_id)
        except Exception:
            logger.exception("Could not release the Docker manager operation lock")
        with _lock:
            _busy = False


def beginOperation(action: str, node_id: str, user_id: int) -> ClusterOperationResponse:
    global _busy
    with _lock:
        if _busy:
            raise InvalidRequest("Another cluster operation is already in progress")
        hadoop, managed = currentNodes()
        settings = loadSettings()
        if action == "add":
            node_id = next((f"datanode{number}" for number in range(3, settings.hdfs_max_datanodes + 1) if f"datanode{number}" not in managed and f"datanode{number}" not in hadoop), "")
            if not node_id:
                raise InvalidRequest("No DataNode slot is available within HDFS_MAX_DATANODES")
        else:
            if action == "recommission":
                if node_id not in managed or not managed[node_id].get("excluded"):
                    raise InvalidRequest("Only a known, excluded DataNode can be recommissioned")
            elif node_id not in hadoop or not hadoop[node_id].get("available"):
                raise InvalidRequest("DataNode is not live in the NameNode")
            if action == "decommission":
                if hadoop[node_id].get("state") != "In Service":
                    raise InvalidRequest("Only an in-service DataNode can be decommissioned")
                live_count = sum(item.get("available") and item.get("state") == "In Service" for item in hadoop.values())
                metrics = storage.nameNodeMetrics()
                if live_count - 1 < settings.hdfs_replication_factor or metrics.get("missing_blocks") != 0 or metrics.get("under_replicated_blocks") != 0:
                    raise InvalidRequest("Remaining DataNodes cannot currently satisfy the replication factor")
        operation_id = uuid.uuid4().hex
        docker_manager.acquireOperation(operation_id)
        _busy = True
        operation = ClusterOperationResponse(operation_id=operation_id, operation=action, node_id=node_id, status="queued", progress="Queued", started_at=now(), updated_at=now())
        _operations[operation_id] = operation
        _executor.submit(runOperation, operation_id, user_id, action, node_id)
        return operation


def getOperation(operation_id: str) -> ClusterOperationResponse:
    operation = _operations.get(operation_id)
    if operation is None:
        raise InvalidRequest("Cluster operation was not found in this backend process")
    return operation
