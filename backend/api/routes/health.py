# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : health.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Saturday December 05 2026
#
# ===========================================================================

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from backend.storage import storage
from backend.services.health import getReadiness

router = APIRouter(tags=["health"])


@router.get("/health", summary="Check backend health")
def getHealth() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/hdfs", summary="Check WebHDFS connectivity", responses={503: {"description": "HDFS is unavailable"}})
def getHdfsHealth() -> dict[str, str]:
    storage.health()
    return {"status": "ok", "service": "hdfs"}


@router.get("/health/ready", summary="Check DBMS, WebHDFS, NameNode and DataNode readiness", responses={503: {"description": "One or more required services are unavailable"}})
def getServiceReadiness() -> JSONResponse:
    status_code, payload = getReadiness()
    return JSONResponse(status_code=status_code, content=payload)
