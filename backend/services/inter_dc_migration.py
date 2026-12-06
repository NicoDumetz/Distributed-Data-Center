# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : inter_dc_migration.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timezone
import hashlib
import json
import logging
import os
from threading import Lock
from uuid import uuid4
from sqlalchemy import select, text
from sqlalchemy.dialects.mysql import insert
from backend.core.errors import InvalidRequest, ResourceNotFound, ServiceUnavailable
from backend.core.config import loadSettings
from backend.db.connection import getDestinationEngine, getEngine
from backend.db.course_models import Article, BeRead, DatabaseRegistry, PopularRank, Read, User
from backend.db.models import Account, AuditLog
from backend.db.sharding import DatabaseFragment
from backend.storage import storage
from backend.storage.webhdfs import WebHdfsStorage

logger = logging.getLogger(__name__)
_lock, _executor, _active, _latest = Lock(), ThreadPoolExecutor(max_workers=1, thread_name_prefix="dc2-migration"), None, None
_operations: dict[str, dict[str, object]] = {}
COURSE_MODELS = (User, Article, Read, BeRead, PopularRank)


def startMigration(user_id: int) -> dict[str, object]:
    global _active, _latest
    with _lock:
        if _active is not None and _operations[_active]["status"] in {"queued", "running"}:
            raise InvalidRequest("A data-center migration is already running")
        operation_id = uuid4().hex
        _operations[operation_id] = {"operation_id": operation_id, "status": "queued", "stage": "queued", "tables": [], "files": {"copied": 0, "verified": 0, "bytes": 0}, "started_at": datetime.now(timezone.utc), "updated_at": datetime.now(timezone.utc)}
        _active = _latest = operation_id
        _executor.submit(runMigration, operation_id, user_id)
        return dict(_operations[operation_id])


def getMigration(operation_id: str | None = None) -> dict[str, object]:
    with _lock:
        selected = operation_id or _active or _latest
        if selected is None or selected not in _operations:
            raise ResourceNotFound("No data-center migration state is available")
        return dict(_operations[selected])


def updateMigration(operation_id: str, **changes: object) -> None:
    with _lock:
        _operations[operation_id].update(changes, updated_at=datetime.now(timezone.utc))


def runMigration(operation_id: str, user_id: int) -> None:
    global _active
    try:
        updateMigration(operation_id, status="running", stage="validating destination")
        destination_hdfs = configuredDestinationHdfs()
        validateDestination(destination_hdfs)
        createDestinationSchema()
        tables = []
        for source_fragment, destination_fragment, model, predicate in migrationPlan():
            count, digest = transferTable(source_fragment, destination_fragment, model, predicate, operation_id)
            tables.append({"table": model.__tablename__, "source": source_fragment.value, "destination": destination_fragment.value, "rows": count, "sha256": digest, "state": "VERIFIED"})
            updateMigration(operation_id, stage=f"copied {model.__tablename__}", tables=list(tables))
        files = transferArticleFiles(destination_hdfs, operation_id)
        updateMigration(operation_id, status="completed", stage="verified; source and API routing unchanged", tables=tables, files=files, completed_at=datetime.now(timezone.utc), source_preserved=True, routing_switched=False)
        from backend.services.audit import recordAudit

        recordAudit(user_id, "dc.migration", "data_center", "dc2", "SUCCESS", {"operation": "dc.migration", "result": "completed", "article_count": sum(item["rows"] for item in tables if item["table"] == "articles"), "copies_created": len(tables)})
    except Exception as error:
        logger.exception("Inter-data-center migration failed")
        updateMigration(operation_id, status="failed", stage="partial; rerun to resume idempotently", error_type=type(error).__name__, source_preserved=True, routing_switched=False)
        try:
            from backend.services.audit import recordAudit

            recordAudit(user_id, "dc.migration", "data_center", "dc2", "FAILURE", {"operation": "dc.migration", "result": "failed"})
        except Exception:
            logger.exception("Could not audit inter-data-center migration failure")
    finally:
        with _lock:
            if _active == operation_id:
                _active = None


def configuredDestinationHdfs() -> WebHdfsStorage:
    url = os.getenv("DC2_HDFS_WEBHDFS_URL", "").strip()
    if not url:
        raise ServiceUnavailable("DC2_HDFS_WEBHDFS_URL must configure the destination NameNode")
    source = loadSettings()
    settings = replace(source, hdfs_webhdfs_url=url.rstrip("/"), hdfs_webhdfs_user=os.getenv("DC2_HDFS_WEBHDFS_USER", "hadoop"), hdfs_webhdfs_timeout=float(os.getenv("DC2_HDFS_TIMEOUT", "10")), hdfs_datanode1_port=int(os.getenv("DC2_HDFS_DATANODE1_PORT", "29864")), hdfs_datanode2_port=int(os.getenv("DC2_HDFS_DATANODE2_PORT", "29865")))
    return WebHdfsStorage(settings)


def validateDestination(destination_hdfs: WebHdfsStorage) -> None:
    source_ids, target_ids = set(), set()
    for fragment in DatabaseFragment:
        source_ids.add(serverUuid(getEngine(fragment)))
        target_ids.add(serverUuid(getDestinationEngine(fragment)))
    if source_ids & target_ids or len(target_ids) != 2:
        raise InvalidRequest("Destination DBMS endpoints must be two distinct servers outside the source data center")
    storage.health()
    destination_hdfs.health()
    if storage.clusterIdentity() == destination_hdfs.clusterIdentity():
        raise InvalidRequest("DC2 HDFS points to the source NameNode cluster")


def serverUuid(engine) -> str:
    with engine.connect() as connection:
        return str(connection.scalar(text("SELECT @@server_uuid")))


def createDestinationSchema() -> None:
    for fragment in DatabaseFragment:
        engine = getDestinationEngine(fragment)
        models = COURSE_MODELS + ((Account, AuditLog, DatabaseRegistry) if fragment is DatabaseFragment.DBMS1 else ())
        for model in models:
            model.__table__.create(engine, checkfirst=True)


def migrationPlan() -> list[tuple]:
    return [
        (DatabaseFragment.DBMS1, DatabaseFragment.DBMS1, User, User.region == "Beijing"),
        (DatabaseFragment.DBMS2, DatabaseFragment.DBMS2, User, User.region == "HongKong"),
        (DatabaseFragment.DBMS1, DatabaseFragment.DBMS1, Article, Article.category == "science"),
        (DatabaseFragment.DBMS1, DatabaseFragment.DBMS2, Article, Article.category == "science"),
        (DatabaseFragment.DBMS2, DatabaseFragment.DBMS2, Article, Article.category == "technology"),
        (DatabaseFragment.DBMS1, DatabaseFragment.DBMS1, Read, None),
        (DatabaseFragment.DBMS2, DatabaseFragment.DBMS2, Read, None),
        (DatabaseFragment.DBMS1, DatabaseFragment.DBMS1, BeRead, BeRead.aid.in_(scienceAids())),
        (DatabaseFragment.DBMS1, DatabaseFragment.DBMS2, BeRead, BeRead.aid.in_(scienceAids())),
        (DatabaseFragment.DBMS2, DatabaseFragment.DBMS2, BeRead, BeRead.aid.in_(technologyAids())),
        (DatabaseFragment.DBMS1, DatabaseFragment.DBMS1, PopularRank, PopularRank.temporal_granularity == "daily"),
        (DatabaseFragment.DBMS2, DatabaseFragment.DBMS2, PopularRank, PopularRank.temporal_granularity.in_(("weekly", "monthly"))),
        (DatabaseFragment.DBMS1, DatabaseFragment.DBMS1, Account, None),
        (DatabaseFragment.DBMS1, DatabaseFragment.DBMS1, AuditLog, None),
    ]


def scienceAids() -> list[str]:
    with getEngine(DatabaseFragment.DBMS1).connect() as connection:
        return list(connection.execute(select(Article.aid).where(Article.category == "science")).scalars())


def technologyAids() -> list[str]:
    with getEngine(DatabaseFragment.DBMS2).connect() as connection:
        return list(connection.execute(select(Article.aid).where(Article.category == "technology")).scalars())


def transferTable(source_fragment: DatabaseFragment, destination_fragment: DatabaseFragment, model, predicate, operation_id: str) -> tuple[int, str]:
    source, target = getEngine(source_fragment), getDestinationEngine(destination_fragment)
    table, batch, copied = model.__table__, [], 0
    statement = select(table).where(predicate) if predicate is not None else select(table)
    with source.connect() as source_connection:
        rows = source_connection.execute(statement.execution_options(stream_results=True)).mappings().yield_per(1000)
        for row in rows:
            batch.append(dict(row))
            if len(batch) == 500:
                copied += writeBatch(target, table, batch)
                batch.clear()
                updateMigration(operation_id, stage=f"copying {table.name}", current_table=table.name, rows_copied=copied)
        if batch:
            copied += writeBatch(target, table, batch)
            updateMigration(operation_id, stage=f"copying {table.name}", current_table=table.name, rows_copied=copied)
    source_digest = tableDigest(source, table, predicate)
    target_digest = tableDigest(target, table, predicate)
    if source_digest != target_digest or source_digest[0] != copied:
        raise ServiceUnavailable(f"{table.name} copy failed row-count or SHA-256 verification")
    return copied, source_digest[1]


def writeBatch(engine, table, batch: list[dict[str, object]]) -> int:
    with engine.begin() as connection:
        statement = insert(table).values(batch)
        keys = [column.name for column in table.columns if column.name not in {item.name for item in table.primary_key.columns}]
        connection.execute(statement.on_duplicate_key_update(**{key: statement.inserted[key] for key in keys}))
    return len(batch)


def tableDigest(engine, table, predicate) -> tuple[int, str]:
    query = select(table).where(predicate) if predicate is not None else select(table)
    query = query.order_by(*table.primary_key.columns)
    digest, count = hashlib.sha256(), 0
    with engine.connect() as connection:
        rows = connection.execute(query.execution_options(stream_results=True)).mappings().yield_per(1000)
        for row in rows:
            digest.update(json.dumps(dict(row), sort_keys=True, default=str, separators=(",", ":")).encode())
            count += 1
    return count, digest.hexdigest()


def transferArticleFiles(destination: WebHdfsStorage, operation_id: str) -> dict[str, int]:
    paths = sorted(storage.listFiles("/articles"))
    max_bytes = int(os.getenv("DC_MIGRATION_MAX_FILE_BYTES", str(128 * 1024 * 1024)))
    copied, total = 0, 0
    for path in paths:
        if not path.startswith("/articles/") or ".." in path.split("/"):
            raise InvalidRequest("Source contains an invalid article HDFS reference")
        size = storage.fileLength(path)
        if size > max_bytes:
            raise InvalidRequest("An article content file exceeds DC_MIGRATION_MAX_FILE_BYTES")
        content = storage.read(path)
        digest = hashlib.sha256(content).hexdigest()
        destination.mkdirs(path.rsplit("/", 1)[0])
        destination.put(path, content)
        if hashlib.sha256(destination.read(path)).hexdigest() != digest:
            raise ServiceUnavailable("An article HDFS file failed SHA-256 verification")
        copied, total = copied + 1, total + size
        updateMigration(operation_id, files={"copied": copied, "verified": copied, "bytes": total, "total": len(paths)})
    return {"copied": copied, "verified": copied, "bytes": total, "total": len(paths)}
