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
from backend.core.errors import ServiceUnavailable
from backend.storage import storage

router = APIRouter(tags=["health"])


@router.get("/health", summary="Check backend health")
def getHealth() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/hdfs", summary="Check WebHDFS connectivity", responses={503: {"description": "HDFS is unavailable"}})
def getHdfsHealth() -> dict[str, str]:
    storage.health()
    return {"status": "ok", "service": "hdfs"}
