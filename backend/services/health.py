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
# Created     : Sunday December 06 2026
#
# ===========================================================================

import logging
from sqlalchemy import text
from backend.core.config import loadSettings
from backend.db.connection import getEngine
from backend.db.sharding import DatabaseFragment
from backend.storage import storage

logger = logging.getLogger(__name__)


def checkDatabase(fragment: DatabaseFragment) -> dict[str, str]:
    try:
        with getEngine(fragment).connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"status": "ok"}
    except Exception:
        logger.exception("Readiness check failed for %s", fragment.value)
        return {"status": "unavailable"}


def checkNameNode() -> tuple[dict[str, str], int | None]:
    try:
        return {"status": "ok"}, storage.liveDataNodeCount()
    except Exception:
        logger.exception("NameNode JMX readiness check failed")
        return {"status": "unavailable"}, None


def getReadiness() -> tuple[int, dict[str, object]]:
    settings = loadSettings()
    dbms1 = checkDatabase(DatabaseFragment.DBMS1)
    dbms2 = checkDatabase(DatabaseFragment.DBMS2)
    try:
        storage.health()
        webhdfs = {"status": "ok"}
    except Exception:
        logger.exception("WebHDFS readiness check failed")
        webhdfs = {"status": "unavailable"}
    namenode, live_count = checkNameNode()
    datanodes = {
        "status": "ok" if live_count is not None and live_count >= settings.expected_datanodes else "unavailable",
        "live": live_count,
        "expected": settings.expected_datanodes,
    }
    checks = {"dbms1": dbms1, "dbms2": dbms2, "namenode": namenode, "webhdfs": webhdfs, "datanodes": datanodes}
    is_ready = all(check["status"] == "ok" for check in checks.values())
    return (200 if is_ready else 503), {"status": "ok" if is_ready else "degraded", "checks": checks}
