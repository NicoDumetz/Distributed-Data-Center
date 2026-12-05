# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : admin.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

from fastapi import APIRouter, Depends, HTTPException, Request, status
from backend.api.audit_middleware import hashAuditTarget
from backend.api.dependencies import requireRoles
from backend.schemas.operations import ClusterOperationResponse, ClusterOverviewResponse, DataNodeListResponse, ReconcileRequest, ReconcileResponse
from backend.core.config import loadSettings
from backend.services import docker_manager
from backend.services.cluster import beginOperation, collectClusterOverview, getOperation
from backend.core.errors import InvalidRequest
from backend.db.models import User
from backend.services.reconciliation import reconcileStorage
from backend.storage import storage

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(requireRoles("ADMIN"))])


@router.get("/cluster/datanodes", response_model=DataNodeListResponse, summary="List registered HDFS DataNodes")
def listDataNodesRoute() -> DataNodeListResponse:
    refreshed_at, nodes = storage.readDataNodeSnapshot()
    metrics = storage.nameNodeMetrics()
    try:
        containers = {item.get("service_id"): item for item in docker_manager.listContainers().get("containers", [])}
    except Exception:
        containers = {}
    for node in nodes:
        node["docker"] = containers.get(str(node["name"]).split(":", 1)[0])
    return DataNodeListResponse(refreshed_at=refreshed_at, nodes=nodes, replication_factor=loadSettings().hdfs_replication_factor, missing_blocks=metrics.get("missing_blocks"), under_replicated_blocks=metrics.get("under_replicated_blocks"))


@router.post("/cluster/datanodes/refresh", response_model=DataNodeListResponse, summary="Refresh the DataNode view from NameNode")
def refreshDataNodesRoute() -> DataNodeListResponse:
    return listDataNodesRoute()


@router.get("/cluster/overview", response_model=ClusterOverviewResponse, summary="Inspect the Compose mini-PACS cluster", description="Combines separate application health checks, NameNode/DataNode JMX, and Docker Engine observations. Missing metrics stay unavailable; this does not discover remote or physical hosts.")
def clusterOverviewRoute() -> ClusterOverviewResponse:
    return collectClusterOverview()


@router.post("/cluster/datanodes", response_model=ClusterOperationResponse, status_code=status.HTTP_202_ACCEPTED, summary="Add a DataNode to the local Compose cluster", description="Creates or starts the next allowlisted DataNode slot with its own persistent Docker volume and waits for NameNode registration. Requires the opt-in Docker manager service.")
def addDataNodeRoute(request: Request, user: User = Depends(requireRoles("ADMIN"))) -> ClusterOperationResponse:
    operation = beginOperation("add", "", user.id)
    request.state.audit_target_id = hashAuditTarget(operation.node_id)
    request.state.audit_details = {"result": "queued", "operation": "add", "node_id": operation.node_id}
    return operation


@router.post("/cluster/datanodes/{node_id}/decommission", response_model=ClusterOperationResponse, status_code=status.HTTP_202_ACCEPTED, summary="Safely decommission a DataNode", description="Uses dfs.hosts.exclude and dfsadmin -refreshNodes. The container stops only after the NameNode confirms decommission and the replication checks pass; its persistent volume is retained.")
def decommissionDataNodeRoute(node_id: str, request: Request, user: User = Depends(requireRoles("ADMIN"))) -> ClusterOperationResponse:
    operation = beginOperation("decommission", node_id, user.id)
    request.state.audit_target_id = hashAuditTarget(node_id)
    request.state.audit_details = {"result": "queued", "operation": "decommission", "node_id": node_id}
    return operation


@router.post("/cluster/datanodes/{node_id}/recommission", response_model=ClusterOperationResponse, status_code=status.HTTP_202_ACCEPTED, summary="Recommission a DataNode", description="Removes the host from dfs.hosts.exclude, refreshes NameNode policy, and starts the same container and volume if needed. Success requires a live In Service NameNode observation.")
def recommissionDataNodeRoute(node_id: str, request: Request, user: User = Depends(requireRoles("ADMIN"))) -> ClusterOperationResponse:
    operation = beginOperation("recommission", node_id, user.id)
    request.state.audit_target_id = hashAuditTarget(node_id)
    request.state.audit_details = {"result": "queued", "operation": "recommission", "node_id": node_id}
    return operation


@router.get("/cluster/operations/{operation_id}", response_model=ClusterOperationResponse, summary="Get a DataNode operation status")
def clusterOperationRoute(operation_id: str) -> ClusterOperationResponse:
    try:
        return getOperation(operation_id)
    except InvalidRequest as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.post("/storage/reconcile", response_model=ReconcileResponse, summary="Inspect and reconcile managed HDFS objects")
def reconcileStorageRoute(payload: ReconcileRequest, request: Request) -> ReconcileResponse:
    request.state.audit_target_id = hashAuditTarget("pacs-storage-reconciliation")
    result = reconcileStorage(payload)
    request.state.audit_details = {"dry_run": payload.dry_run, "delete_count": len(payload.delete_orphan_ids), "issue_count": result.issue_count}
    return result
