# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : database_monitor.py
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
from sqlalchemy import text
from backend.db.connection import databaseUrl, getEngine
from backend.db.course_models import Article
from backend.db.sharding import DatabaseFragment

logger = logging.getLogger(__name__)
COURSE_TABLES = ("users", "articles", "reads", "be_read", "popular_rank")
STATUS_NAMES = ("Uptime", "Threads_connected", "Queries", "Questions", "Slow_queries", "Connections", "Com_select", "Com_insert", "Com_update", "Com_delete")


def collectDatabaseSnapshot(fragment: DatabaseFragment) -> dict[str, object]:
    observed_at = datetime.now(timezone.utc)
    host = databaseUrl(fragment).host
    port = databaseUrl(fragment).port
    snapshot: dict[str, object] = {"id": fragment.value, "host": host, "port": port, "status": "unavailable", "observed_at": None, "source": "MySQL SQL / information_schema", "tables": [], "workload": {"status": "unavailable", "values": None}}
    try:
        with getEngine(fragment).connect() as connection:
            identity = connection.execute(text("SELECT @@hostname, @@port, DATABASE()")).one()
            stats = connection.execute(text("SELECT TABLE_NAME, TABLE_ROWS, DATA_LENGTH, INDEX_LENGTH FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE()")).all()
            values = {row[0]: {"rows_estimate": int(row[1]) if row[1] is not None else None, "data_bytes": int(row[2]) if row[2] is not None else None, "index_bytes": int(row[3]) if row[3] is not None else None} for row in stats}
            status_rows = connection.execute(text("SHOW GLOBAL STATUS WHERE Variable_name IN (" + ",".join(f"'{name}'" for name in STATUS_NAMES) + ")")).all()
        snapshot.update({"host": str(identity[0]), "port": int(identity[1]), "database": str(identity[2]), "status": "ok", "observed_at": observed_at, "tables": [{"name": name, "present": name in values, **values.get(name, {"rows_estimate": None, "data_bytes": None, "index_bytes": None})} for name in COURSE_TABLES], "workload": {"status": "available", "source": "SHOW GLOBAL STATUS", "observed_at": observed_at, "values": {key: int(value) for key, value in status_rows}}})
    except Exception as error:
        logger.warning("DBMS monitoring unavailable for %s: %s", fragment.value, type(error).__name__)
        snapshot["error_type"] = type(error).__name__
    return snapshot


def articleScienceDigest(fragment: DatabaseFragment) -> tuple[int, str] | None:
    try:
        digest = hashlib.sha256()
        count = 0
        with getEngine(fragment).connect() as connection:
            rows = connection.execute(Article.__table__.select().where(Article.category == "science").order_by(Article.aid).execution_options(stream_results=True)).mappings().yield_per(1000)
            for row in rows:
                content = {key: row[key] for key in ("aid", "title", "category", "abstract", "articleTags", "authors", "language", "text", "image", "video")}
                digest.update(json.dumps(content, sort_keys=True, default=str, separators=(",", ":")).encode("utf-8"))
                count += 1
        return count, digest.hexdigest()
    except Exception as error:
        logger.warning("Science replica comparison unavailable for %s: %s", fragment.value, type(error).__name__)
        return None


def collectDatabaseMonitoring() -> dict[str, object]:
    dbms = [collectDatabaseSnapshot(fragment) for fragment in DatabaseFragment]
    replica1 = articleScienceDigest(DatabaseFragment.DBMS1)
    replica2 = articleScienceDigest(DatabaseFragment.DBMS2)
    status = "available" if replica1 is not None and replica2 is not None else "unavailable"
    consistency = replica1 == replica2 if status == "available" else None
    return {"collected_at": datetime.now(timezone.utc), "dbms": dbms, "science_article_replica": {"status": status, "consistent": consistency, "dbms1": {"rows": replica1[0], "sha256": replica1[1]} if replica1 else None, "dbms2": {"rows": replica2[0], "sha256": replica2[1]} if replica2 else None, "source": "ordered Article metadata SHA-256"}}
