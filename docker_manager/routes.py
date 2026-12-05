# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : routes.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

from typing import Any
from fastapi import APIRouter, Header, HTTPException
from docker_manager import docker_service, security
from docker_manager.schemas import ExclusionRequest, OperationRequest

router = APIRouter()


@router.get("/health")
def health() -> dict[str, str]:
    try:
        docker_service.managerClient().ping()
        return {"status": "ok"}
    except Exception as error:
        raise HTTPException(status_code=503, detail="Docker Engine is unavailable") from error


@router.get("/internal/containers")
def containers(x_manager_token: str | None = Header(default=None)) -> dict[str, Any]:
    security.authenticate(x_manager_token)
    try:
        return docker_service.readContainerObservations()
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=503, detail="Docker observations are unavailable") from error


@router.get("/internal/nodes")
def nodes(x_manager_token: str | None = Header(default=None)) -> dict[str, Any]:
    security.authenticate(x_manager_token)
    try:
        return docker_service.readNodeInventory()
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=503, detail="DataNode inventory is unavailable") from error


@router.post("/internal/operations/acquire")
def acquireOperation(payload: OperationRequest, x_manager_token: str | None = Header(default=None)) -> dict[str, str]:
    return security.acquireOperation(payload, x_manager_token)


@router.post("/internal/operations/release")
def releaseOperation(payload: OperationRequest, x_manager_token: str | None = Header(default=None)) -> dict[str, str]:
    return security.releaseOperation(payload, x_manager_token)


@router.post("/internal/nodes/{node_id}/start")
def startNode(node_id: str, x_manager_token: str | None = Header(default=None), x_operation_id: str | None = Header(default=None)) -> dict[str, str]:
    security.authenticate(x_manager_token)
    security.requireOperation(x_operation_id)
    try:
        return docker_service.startDataNode(node_id)
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=503, detail="DataNode start failed") from error


@router.post("/internal/nodes/{node_id}/exclude")
def excludeNode(node_id: str, payload: ExclusionRequest, x_manager_token: str | None = Header(default=None), x_operation_id: str | None = Header(default=None)) -> dict[str, Any]:
    security.authenticate(x_manager_token)
    security.requireOperation(x_operation_id)
    try:
        return docker_service.updateNodeExclusion(node_id, payload.excluded)
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=503, detail="DataNode exclusion update failed") from error


@router.post("/internal/nodes/{node_id}/stop")
def stopNode(node_id: str, x_manager_token: str | None = Header(default=None), x_operation_id: str | None = Header(default=None)) -> dict[str, str]:
    security.authenticate(x_manager_token)
    security.requireOperation(x_operation_id)
    try:
        return docker_service.stopDataNode(node_id)
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=503, detail="DataNode stop failed") from error
