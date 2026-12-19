# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : audit_middleware.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

import hashlib
import json
import logging
from time import perf_counter
from fastapi import FastAPI, Request
from starlette.concurrency import run_in_threadpool
from backend.services.audit import recordAudit

logger = logging.getLogger(__name__)


def hashAuditTarget(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def auditOperation(method: str, route: str) -> tuple[str, str] | None:
    if route.startswith(("/admin/databases/", "/admin/monitoring/databases/")):
        if route.endswith("/replicate") and method == "POST":
            return "dbms.replicate", "dbms"
        if route.endswith("/standby/promote") and method == "POST":
            return "dbms.standby.promote", "dbms"
        return ("dbms.expand" if route.endswith("/expand") else "dbms.retire", "dbms") if method == "POST" else None
    if route.startswith("/admin/migrations/interdc") and method == "POST":
        return "dc.migration", "data_center"
    if route == "/admin/derived/popular-rank/rebuild" or route == "/admin/derived/be-read/rebuild":
        return "derived.rebuild", "derived_data"
    if route.startswith("/admin/derived/") and method == "POST":
        return "derived.rebuild", "derived_data"
    if route.startswith("/articles/") and "/contents/" in route:
        return ("article.content.upload" if method == "POST" else "article.content.download", "article")
    if route == "/admin/cluster/datanodes/refresh" and method == "POST":
        return "cluster.datanodes.refresh", "hdfs_cluster"
    if route == "/admin/cluster/datanodes" and method == "POST":
        return "cluster.datanode.add", "hdfs_cluster"
    if route == "/admin/cluster/datanodes/{node_id}/decommission" and method == "POST":
        return "cluster.datanode.decommission", "hdfs_cluster"
    if route == "/admin/cluster/datanodes/{node_id}/recommission" and method == "POST":
        return "cluster.datanode.recommission", "hdfs_cluster"
    if route == "/auth/login" and method == "POST":
        return "auth.login", "user"
    resource = route.strip("/").split("/", 1)[0]
    if resource not in {"catalog", "articles", "reads", "be-read", "popular-rank", "accounts"}:
        return None
    if method == "POST":
        action = "create"
    elif method == "PUT":
        action = "update"
    elif method == "DELETE":
        action = "delete"
    else:
        return None
    singular = {"catalog": "course_user", "articles": "article", "reads": "read", "be-read": "be_read", "popular-rank": "popular_rank", "accounts": "account"}[resource]
    return f"{singular}.{action}", singular


def registerAuditMiddleware(app: FastAPI) -> None:
    @app.middleware("http")
    async def auditRequests(request: Request, call_next):
        started_at = perf_counter()
        try:
            response = await call_next(request)
            route_template = getattr(request.scope.get("route"), "path", "")
            operation = auditOperation(request.method, route_template)
            if operation is not None:
                await writeAuditEvent(request, operation, route_template, response.status_code, started_at)
            return response
        except Exception:
            route_template = getattr(request.scope.get("route"), "path", "")
            operation = auditOperation(request.method, route_template)
            if operation is not None:
                await writeAuditEvent(request, operation, route_template, 500, started_at)
            raise


async def writeAuditEvent(request: Request, operation: tuple[str, str], route: str, status_code: int, started_at: float) -> None:
    action, target_type = operation
    path_values = request.path_params
    target_id = getattr(request.state, "audit_target_id", None)
    if target_id is None and path_values:
        target_id = hashAuditTarget(json.dumps(path_values, sort_keys=True, separators=(",", ":")))
    if action == "auth.login" and getattr(request.state, "user_id", None):
        target_id = hashAuditTarget(str(request.state.user_id))
    details = {
        "method": request.method,
        "route": route,
        "status_code": status_code,
        "duration_ms": round((perf_counter() - started_at) * 1000),
    }
    if status_code >= 400:
        details["error_type"] = f"http_{status_code}"
    details.update({key: value for key, value in getattr(request.state, "audit_details", {}).items() if key in {"dry_run", "result", "operation", "node_id", "article_count", "read_count", "copies_created"}})
    try:
        await run_in_threadpool(recordAudit, getattr(request.state, "user_id", None) or getattr(request.state, "audit_user_id", None), action, target_type, target_id, "SUCCESS" if status_code < 400 else "FAILURE", details)
    except Exception:
        logger.exception("Audit middleware could not record action %s", action)
