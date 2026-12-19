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
from datetime import datetime, timedelta, timezone
import hashlib
import json
import logging
import os
from contextvars import ContextVar
from uuid import uuid4
from sqlalchemy import select, text, update
from sqlalchemy.dialects.mysql import insert
from sqlalchemy.exc import IntegrityError
from backend.core.errors import InvalidRequest, ResourceNotFound, ServiceUnavailable
from backend.core.config import loadSettings
from backend.db.connection import getDestinationEngine, getEngine, openGlobalSession
from backend.db.course_models import Article, BeRead, DatabaseRegistry, PopularRank, Read, User
from backend.db.models import Account, AuditLog, MigrationOperation, UserUidRegistry, UserUidSequence
from backend.db.sharding import DatabaseFragment
from backend.db.upserts import updateOnDuplicate
from backend.storage import storage
from backend.storage.webhdfs import WebHdfsStorage

logger = logging.getLogger(__name__)
_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="dc2-migration")
_lease_owner: ContextVar[str | None] = ContextVar("dc_migration_lease_owner", default=None)
LEASE_SECONDS = 900
COURSE_MODELS = (User, Article, Read, BeRead, PopularRank)


def startMigration(user_id: int) -> dict[str, object]:
    try:
        with openGlobalSession() as session, session.begin():
            operation_id = createOrResumeOperation(session)
    except IntegrityError:
        with openGlobalSession() as session:
            operation_id = session.scalar(select(MigrationOperation.operation_id).where(MigrationOperation.active_slot == 1))
        if operation_id is None:
            raise ServiceUnavailable("Could not create or locate the active migration operation")
    owner = uuid4().hex
    if claimMigration(operation_id, owner):
        _executor.submit(runMigration, operation_id, user_id, owner)
    return getMigration(operation_id)


def createOrResumeOperation(session) -> str:
    operation = session.scalar(select(MigrationOperation).where(MigrationOperation.active_slot == 1))
    if operation is None:
        operation = session.scalar(select(MigrationOperation).where(MigrationOperation.status == "failed").order_by(MigrationOperation.started_at.desc()).limit(1))
        if operation is not None:
            operation.status, operation.stage, operation.active_slot = "queued", "retry requested", 1
            operation.lease_owner, operation.lease_until, operation.completed_at = None, None, None
            operation.error_type, operation.error_message = None, None
        else:
            operation = MigrationOperation(operation_id=uuid4().hex, source_data_center="dc1", destination_data_center="dc2", status="queued", stage="queued", progress={"tables": [], "files": {"copied": 0, "verified": 0, "bytes": 0}}, active_slot=1)
            session.add(operation)
            session.flush()
    return operation.operation_id


def getMigration(operation_id: str | None = None) -> dict[str, object]:
    with openGlobalSession() as session:
        if operation_id:
            operation = session.scalar(select(MigrationOperation).where(MigrationOperation.operation_id == operation_id))
        else:
            operation = session.scalar(select(MigrationOperation).where(MigrationOperation.active_slot == 1))
            if operation is None:
                operation = session.scalar(select(MigrationOperation).order_by(MigrationOperation.started_at.desc()).limit(1))
        if operation is None:
            raise ResourceNotFound("No data-center migration state is available")
        return serializeMigration(operation)


def updateMigration(operation_id: str, **changes: object) -> None:
    owner = _lease_owner.get()
    if owner is None:
        raise RuntimeError("Migration updates require the active worker lease")
    with openGlobalSession() as session, session.begin():
        operation = session.scalar(select(MigrationOperation).where(MigrationOperation.operation_id == operation_id, MigrationOperation.lease_owner == owner))
        if operation is None:
            raise ServiceUnavailable("Migration worker lease expired or was replaced")
        progress = dict(operation.progress or {})
        for key in ("tables", "files", "current_table", "rows_copied"):
            if key in changes:
                progress[key] = changes.pop(key)
        operation.progress = progress
        for key in ("status", "stage", "error_type", "error_message"):
            if key in changes:
                setattr(operation, key, changes[key])
        if operation.status in {"completed", "failed"}:
            operation.active_slot, operation.lease_owner, operation.lease_until = None, None, None
            operation.completed_at = datetime.now(timezone.utc)
        else:
            operation.lease_until = datetime.now(timezone.utc) + timedelta(seconds=LEASE_SECONDS)
        operation.updated_at = datetime.now(timezone.utc)


def claimMigration(operation_id: str, owner: str) -> bool:
    now = datetime.now(timezone.utc)
    with openGlobalSession() as session, session.begin():
        result = session.execute(update(MigrationOperation).where(MigrationOperation.operation_id == operation_id, MigrationOperation.active_slot == 1, MigrationOperation.status.in_(("queued", "running")), (MigrationOperation.lease_until.is_(None) | (MigrationOperation.lease_until < now))).values(status="running", stage="resuming", lease_owner=owner, lease_until=now + timedelta(seconds=LEASE_SECONDS)))
        return result.rowcount == 1


def serializeMigration(operation: MigrationOperation) -> dict[str, object]:
    return {"operation_id": operation.operation_id, "source_data_center": operation.source_data_center, "destination_data_center": operation.destination_data_center, "status": operation.status, "stage": operation.stage, **(operation.progress or {}), "started_at": operation.started_at, "updated_at": operation.updated_at, "completed_at": operation.completed_at, "error_type": operation.error_type, "error_message": operation.error_message, "source_preserved": True, "routing_switched": False}


def runMigration(operation_id: str, user_id: int, owner: str) -> None:
    token = _lease_owner.set(owner)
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
        updateMigration(operation_id, status="completed", stage="verified; source and API routing unchanged", tables=tables, files=files)
        from backend.services.audit import recordAudit

        recordAudit(user_id, "dc.migration", "data_center", "dc2", "SUCCESS", {"operation": "dc.migration", "result": "completed", "article_count": sum(item["rows"] for item in tables if item["table"] == "articles"), "copies_created": len(tables)})
    except Exception as error:
        logger.exception("Inter-data-center migration failed")
        updateMigration(operation_id, status="failed", stage="partial; rerun to resume idempotently", error_type=type(error).__name__, error_message=f"Migration stopped with {type(error).__name__}; retry to resume the idempotent copy")
        try:
            from backend.services.audit import recordAudit

            recordAudit(user_id, "dc.migration", "data_center", "dc2", "FAILURE", {"operation": "dc.migration", "result": "failed"})
        except Exception:
            logger.exception("Could not audit inter-data-center migration failure")
    finally:
        _lease_owner.reset(token)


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
        models = COURSE_MODELS + ((Account, AuditLog, DatabaseRegistry, UserUidRegistry, UserUidSequence) if fragment is DatabaseFragment.DBMS1 else ())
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
        (DatabaseFragment.DBMS1, DatabaseFragment.DBMS1, UserUidRegistry, None),
        (DatabaseFragment.DBMS1, DatabaseFragment.DBMS1, UserUidSequence, None),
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
        primary_keys = set(table.primary_key.columns.keys())
        keys = [column.key for column in table.columns if column.key not in primary_keys]
        connection.execute(updateOnDuplicate(statement, table, keys))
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
