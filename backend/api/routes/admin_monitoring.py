# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : admin_monitoring.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Request
from backend.api.audit_middleware import hashAuditTarget
from backend.api.dependencies import requireRoles
from backend.core.errors import InvalidRequest
from backend.schemas.operations import DbmsRetireRequest, StandbyPromoteRequest
from backend.services.database_monitor import collectDatabaseMonitoring
from backend.services.dbms_admin import expandConfiguredDbms, listRegisteredDbms, retireConfiguredDbms
from backend.services.standby import promoteStandby, replicaStatus
from backend.db.sharding import DatabaseFragment
from backend.services.audit import recordAudit
from backend.storage import storage

router = APIRouter(prefix="/admin/monitoring", tags=["admin"], dependencies=[Depends(requireRoles("ADMIN"))])


@router.get("/databases", summary="Inspect DBMS health, managed fragments, table estimates and workload")
def databaseMonitoringRoute() -> dict[str, object]:
    result = collectDatabaseMonitoring()
    result["registered_additional_dbms"] = listRegisteredDbms()
    return result


@router.post("/databases/expand", summary="Add the allowlisted DBMS3 and replicate Science metadata", description="Uses only DBMS3_* settings from .env. The destination must already be provisioned, distinct, writable, and reachable. Copies Science articles and Be-Read, verifies counts and hashes, then registers it. Does not accept a host or credentials in the request.")
def expandDatabaseRoute(request: Request) -> dict[str, object]:
    request.state.audit_target_id = hashAuditTarget("DBMS3")
    request.state.audit_details = {"operation": "dbms.expand", "result": "started"}
    result = expandConfiguredDbms()
    request.state.audit_details = {"operation": "dbms.expand", "result": result["state"], "article_count": result["counts"].get("articles", 0)}
    return result


@router.post("/databases/{dbms_id}/retire", summary="Simulate or retire the configured additional DBMS", description="DBMS1 and DBMS2 cannot be retired while their unique mandatory fragments remain. DBMS3 is retired from the registry only after Science and Be-Read replicas verify; the server and its data are never deleted.")
def retireDatabaseRoute(dbms_id: str, payload: DbmsRetireRequest, request: Request) -> dict[str, object]:
    request.state.audit_target_id = hashAuditTarget(dbms_id)
    request.state.audit_details = {"operation": "dbms.retire", "result": "dry_run" if payload.dry_run else "requested"}
    try:
        return retireConfiguredDbms(dbms_id, payload.dry_run)
    except ValueError as error:
        raise InvalidRequest(str(error)) from error


@router.get("/databases/standby", summary="Inspect configured MySQL standby replication health")
def standbyStatusRoute() -> list[dict[str, object]]:
    return [replicaStatus(fragment) for fragment in DatabaseFragment]


@router.post("/databases/{dbms_id}/standby/promote", summary="Fence and promote a caught-up MySQL standby", description="Requires confirm=true. Verifies running replication, zero lag, read-only state, and exact table digests before fencing the primary. Promotion does not rewrite .env or reroute the running API; restart FastAPI with the standby endpoint before accepting writes.")
def promoteStandbyRoute(dbms_id: str, payload: StandbyPromoteRequest, request: Request, actor=Depends(requireRoles("ADMIN"))) -> dict[str, object]:
    fragments = {fragment.value: fragment for fragment in DatabaseFragment}
    fragment = fragments.get(dbms_id)
    if fragment is None or not payload.confirm:
        raise InvalidRequest("Use DBMS1 or DBMS2 and set confirm=true only after reviewing GET /admin/monitoring/databases/standby")
    request.state.audit_target_id = hashAuditTarget(dbms_id)
    request.state.audit_details = {"operation": "dbms.standby.promote", "result": "started"}
    recordAudit(getattr(actor, "id", None), "dbms.standby.promote", "dbms", hashAuditTarget(dbms_id), "STARTED", {"operation": "dbms.standby.promote", "result": "started"})
    result = promoteStandby(fragment, confirm=payload.confirm)
    request.state.audit_details = {"operation": "dbms.standby.promote", "result": str(result["state"])}
    return result


@router.get("/hdfs", summary="Inspect complementary HDFS capacity and block health")
def hdfsMonitoringRoute() -> dict[str, object]:
    observed_at = datetime.now(timezone.utc)
    try:
        return {"status": "ok", "source": "NameNode JMX", "observed_at": observed_at, "metrics": storage.nameNodeMetrics()}
    except Exception as error:
        return {"status": "unavailable", "source": "NameNode JMX", "observed_at": observed_at, "metrics": None, "error_type": type(error).__name__}
