# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : admin_migration.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

from fastapi import APIRouter, Depends, Request, status
from backend.api.audit_middleware import hashAuditTarget
from backend.api.dependencies import requireRoles
from backend.services.inter_dc_migration import getMigration, startMigration

router = APIRouter(prefix="/admin/migrations", tags=["admin"], dependencies=[Depends(requireRoles("ADMIN"))])


@router.post("/interdc", status_code=status.HTTP_202_ACCEPTED, summary="Start or resume a verified migration to configured DC2", description="Uses only DC2_* environment settings. Copies region/category fragments and /articles HDFS files in bounded batches, verifies row counts and SHA-256, preserves the source and does not change API routing. Repeat POST after a failure to resume idempotently.")
def startInterDcMigrationRoute(request: Request, actor=Depends(requireRoles("ADMIN"))) -> dict[str, object]:
    operation = startMigration(actor.id)
    request.state.audit_target_id = hashAuditTarget("dc2")
    request.state.audit_details = {"operation": "dc.migration", "result": "queued"}
    return operation


@router.get("/interdc", summary="Get the active or latest in-process DC2 migration state")
def currentInterDcMigrationRoute() -> dict[str, object]:
    return getMigration()


@router.get("/interdc/{operation_id}", summary="Get a DC2 migration operation state")
def interDcMigrationRoute(operation_id: str) -> dict[str, object]:
    return getMigration(operation_id)
