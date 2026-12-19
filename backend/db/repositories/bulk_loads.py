# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : bulk_loads.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Saturday December 19 2026
#
# ===========================================================================

from sqlalchemy import select, text
from backend.core.errors import InvalidRequest
from backend.db.connection import getEngine, openGlobalSession
from backend.db.models import BulkLoadOperation
from backend.db.sharding import DatabaseFragment


def loadStatus(load_id: str) -> dict[str, object] | None:
    with openGlobalSession() as session:
        row = session.get(BulkLoadOperation, load_id)
        return {"load_id": row.load_id, "status": row.status, "checkpoint": row.checkpoint, "report": row.report, "error_type": row.error_type, "updated_at": row.updated_at} if row else None


def latestLoadStatus() -> dict[str, object] | None:
    with openGlobalSession() as session:
        row = session.scalar(select(BulkLoadOperation).order_by(BulkLoadOperation.updated_at.desc()).limit(1))
        return {"load_id": row.load_id, "status": row.status, "checkpoint": row.checkpoint, "report": row.report, "error_type": row.error_type, "updated_at": row.updated_at} if row else None


def saveLoadState(load_id: str, manifest: str, checkpoint: dict[str, object], status: str, report: dict[str, object] | None = None, error_type: str | None = None) -> None:
    with openGlobalSession() as session, session.begin():
        row = session.get(BulkLoadOperation, load_id)
        if row is None:
            row = BulkLoadOperation(load_id=load_id, source_manifest=manifest, status=status, checkpoint=checkpoint)
            session.add(row)
        elif row.source_manifest != manifest:
            raise InvalidRequest("This load ID is already associated with a different source manifest")
        row.status, row.checkpoint, row.report, row.error_type = status, checkpoint, report, error_type


def acquireLoadLock(load_id: str):
    connection = getEngine(DatabaseFragment.DBMS1).connect()
    acquired = connection.scalar(text("SELECT GET_LOCK(:lock_name, 0)"), {"lock_name": f"bulk-load:{load_id[:50]}"})
    if acquired != 1:
        connection.close()
        raise InvalidRequest("This dataset load is already running")
    return connection


def releaseLoadLock(connection, load_id: str) -> None:
    try:
        connection.execute(text("SELECT RELEASE_LOCK(:lock_name)"), {"lock_name": f"bulk-load:{load_id[:50]}"})
    finally:
        connection.close()
