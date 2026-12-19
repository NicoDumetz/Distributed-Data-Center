# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : standby.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

from datetime import datetime, timezone
import hashlib
import json
import logging
import os
import time
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import Engine, URL
from backend.core.errors import InvalidRequest, ServiceUnavailable
from backend.db.connection import getEngine
from backend.db.course_models import Article, BeRead, PopularRank, Read, User
from backend.db.models import Account, AuditLog
from backend.db.sharding import DatabaseFragment

logger = logging.getLogger(__name__)
COURSE_MODELS = (User, Article, Read, BeRead, PopularRank)


def getStandbyEngine(fragment: DatabaseFragment) -> Engine:
    prefix = f"{fragment.name.upper()}_STANDBY"
    password = os.getenv(f"{prefix}_ROOT_PASSWORD")
    host = os.getenv(f"{prefix}_HOST")
    if not password or not host:
        raise ServiceUnavailable(f"{fragment.value} standby is not configured")
    url = URL.create("mysql+pymysql", username=os.getenv(f"{prefix}_USER", "root"), password=password, host=host, port=int(os.getenv(f"{prefix}_PORT", "3318" if fragment is DatabaseFragment.DBMS1 else "3319")), database=os.getenv("MYSQL_DATABASE", "distributed_data_center"), query={"charset": "utf8mb4"})
    return create_engine(url, pool_pre_ping=True, pool_recycle=1800)


def replicaStatus(fragment: DatabaseFragment) -> dict[str, object]:
    observed_at = datetime.now(timezone.utc)
    try:
        engine = getStandbyEngine(fragment)
        with engine.connect() as connection:
            replica = connection.execute(text("SHOW REPLICA STATUS")).mappings().first()
            read_only = bool(connection.scalar(text("SELECT @@global.read_only")))
        state = {"dbms_id": fragment.value, "status": "configured" if replica else "not_configured", "source_host": replica.get("Source_Host") if replica else None, "io_running": replica.get("Replica_IO_Running") if replica else None, "sql_running": replica.get("Replica_SQL_Running") if replica else None, "seconds_behind_source": replica.get("Seconds_Behind_Source") if replica else None, "read_only": read_only, "last_io_error": bool(replica.get("Last_IO_Error")) if replica else None, "last_sql_error": bool(replica.get("Last_SQL_Error")) if replica else None, "observed_at": observed_at, "source": "MySQL SHOW REPLICA STATUS"}
        state["automatic_failover"] = {"state": "blocked", "reason": "Compose has no independent quorum or fencing witness to prove the old primary is stopped or isolated. Automatic promotion could create split-brain; use the reviewed controlled promotion."}
        return state
    except Exception as error:
        logger.warning("Standby status unavailable for %s: %s", fragment.value, type(error).__name__)
        return {"dbms_id": fragment.value, "status": "unavailable", "read_only": None, "observed_at": observed_at, "source": "MySQL SHOW REPLICA STATUS", "error_type": type(error).__name__, "automatic_failover": {"state": "blocked", "reason": "Primary/standby state cannot be verified, and this Compose topology has no independent fencing witness."}}


def mirrorDigest(engine: Engine, fragment: DatabaseFragment) -> dict[str, tuple[int, str]]:
    models = COURSE_MODELS + ((Account, AuditLog) if fragment is DatabaseFragment.DBMS1 else ())
    result = {}
    for model in models:
        digest, count = hashlib.sha256(), 0
        primary_keys = list(model.__table__.primary_key.columns)
        with engine.connect() as connection:
            rows = connection.execute(select(model.__table__).order_by(*primary_keys).execution_options(stream_results=True)).mappings().yield_per(1000)
            for row in rows:
                digest.update(json.dumps(dict(row), sort_keys=True, default=str, separators=(",", ":")).encode())
                count += 1
        result[model.__tablename__] = count, digest.hexdigest()
    return result


def promoteStandby(fragment: DatabaseFragment, confirm: bool, timeout_seconds: int = 60) -> dict[str, object]:
    if not confirm:
        raise InvalidRequest("Promotion requires confirm=true after reviewing the standby status")
    primary, standby = getEngine(fragment), getStandbyEngine(fragment)
    if not catchUpStandby(primary, standby, timeout_seconds):
        raise InvalidRequest("Standby is not healthy, caught up, and read-only; promotion refused")
    with primary.begin() as connection:
        connection.execute(text("SET GLOBAL super_read_only = ON"))
    try:
        if not catchUpStandby(primary, standby, timeout_seconds, primary_fenced=True) or mirrorDigest(primary, fragment) != mirrorDigest(standby, fragment):
            raise InvalidRequest("Standby data does not exactly match the fenced primary")
        with standby.begin() as connection:
            connection.execute(text("STOP REPLICA"))
            connection.execute(text("SET GLOBAL super_read_only = OFF"))
            connection.execute(text("SET GLOBAL read_only = OFF"))
        return {"dbms_id": fragment.value, "state": "PROMOTED_ROUTE_UPDATE_REQUIRED", "primary_fenced": True, "standby_writable": True, "source_retained": True, "promoted_at": datetime.now(timezone.utc), "next_step": f"Set {fragment.name.upper()}_HOST and {fragment.name.upper()}_PORT to the standby endpoint, then restart FastAPI before accepting writes."}
    except Exception:
        logger.exception("Standby promotion did not complete for %s; primary remains fenced for safety", fragment.value)
        raise


def catchUpStandby(primary: Engine, standby: Engine, timeout_seconds: int, primary_fenced: bool = False) -> bool:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        try:
            with primary.connect() as connection:
                primary_read_only = bool(connection.scalar(text("SELECT @@global.read_only")))
            with standby.connect() as connection:
                status = connection.execute(text("SHOW REPLICA STATUS")).mappings().first()
                read_only = bool(connection.scalar(text("SELECT @@global.read_only")))
            if status and status.get("Replica_IO_Running") == "Yes" and status.get("Replica_SQL_Running") == "Yes" and status.get("Seconds_Behind_Source") == 0 and read_only and primary_read_only == primary_fenced:
                return True
        except Exception as error:
            logger.debug("Standby catch-up check unavailable: %s", type(error).__name__)
        time.sleep(2)
    return False
