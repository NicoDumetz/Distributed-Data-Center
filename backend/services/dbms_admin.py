# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : dbms_admin.py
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
from threading import Event, Lock
from sqlalchemy import func, select, text
from sqlalchemy.dialects.mysql import insert
from backend.core.errors import InvalidRequest, ResourceNotFound, ServiceUnavailable
from backend.db.connection import getEngine, getExpansionEngine, openSession
from backend.db.course_models import Article, BeRead, DatabaseRegistry
from backend.db.sharding import DatabaseFragment
from backend.db.upserts import updateOnDuplicate

logger = logging.getLogger(__name__)
_operation_lock = Lock()
_sync_failed = Event()


def activeReplica() -> DatabaseRegistry | None:
    with openSession(DatabaseFragment.DBMS1) as session:
        row = session.get(DatabaseRegistry, "DBMS3")
        return row if row and row.state == "ACTIVE" else None


def configuredTarget():
    try:
        return getExpansionEngine()
    except (RuntimeError, ValueError) as error:
        raise ServiceUnavailable("Configure DBMS3 in .env and start it with ./dev.sh dbms3") from error


def registeredTarget(row: DatabaseRegistry):
    target = configuredTarget()
    if (target.url.host, target.url.port) != (row.hostname, row.port):
        raise InvalidRequest("Configured DBMS3 does not match its registration")
    return target


def dbms3Status() -> dict[str, object]:
    row = activeReplica()
    if row is None:
        return {"active": False}
    try:
        with registeredTarget(row).connect() as connection:
            articles = connection.scalar(select(func.count()).select_from(Article).where(Article.category == "science"))
            aggregates = connection.scalar(select(func.count()).select_from(BeRead))
        return {"active": True, "available": True, "articles": articles, "be_read": aggregates, "sync_failed": _sync_failed.is_set()}
    except Exception:
        return {"active": True, "available": False}


def syncActiveReplica(aid: str | None = None) -> None:
    """Keep optional copies separate from the success of mandatory fragment writes."""
    with _operation_lock:
        try:
            row = activeReplica()
            if row is None:
                return
            target = registeredTarget(row)
            if aid is None:
                copyScienceReplica()
            else:
                copyRows(Article, (Article.category == "science") & (Article.aid == aid), target)
        except Exception:
            _sync_failed.set()
            logger.exception("DBMS3 replication failed. Run Replicate data to retry.")


def expandConfiguredDbms(*, refresh: bool = False) -> dict[str, object]:
    if not _operation_lock.acquire(blocking=False):
        raise InvalidRequest("A DBMS administration operation is already running")
    try:
        if refresh and not activeReplica():
            raise InvalidRequest("Add DBMS3 before replicating data")
        return copyScienceReplica()
    except Exception:
        _sync_failed.set()
        raise
    finally:
        _operation_lock.release()


def copyScienceReplica() -> dict[str, object]:
    row = activeReplica()
    target = registeredTarget(row) if row else configuredTarget()
    identity = validateExpansionTarget(target)
    Article.__table__.create(target, checkfirst=True)
    BeRead.__table__.create(target, checkfirst=True)
    counts = {}
    for model, predicate in ((Article, Article.category == "science"), (BeRead, BeRead.aid.in_(scienceAids()))):
        counts[model.__tablename__] = copyRows(model, predicate, target)
    source_digest = tableDigest(getEngine(DatabaseFragment.DBMS1), Article, Article.category == "science")
    target_digest = tableDigest(target, Article, Article.category == "science")
    source_aggregate_digest = tableDigest(getEngine(DatabaseFragment.DBMS1), BeRead, BeRead.aid.in_(scienceAids()))
    target_aggregate_digest = tableDigest(target, BeRead, BeRead.aid.in_(scienceAids()))
    if source_digest != target_digest or source_aggregate_digest != target_aggregate_digest:
        raise ServiceUnavailable("DBMS3 science copy failed row-count or SHA-256 verification")
    registerDbms(identity[0], identity[1])
    _sync_failed.clear()
    return {"dbms_id": "DBMS3", "state": "ACTIVE", "role": "SCIENCE_REPLICA", "counts": counts, "article_verification": {"rows": target_digest[0], "sha256": target_digest[1]}, "aggregate_verification": {"rows": target_aggregate_digest[0], "sha256": target_aggregate_digest[1]}, "verified_at": datetime.now(timezone.utc)}


def validateExpansionTarget(engine) -> tuple[str, int]:
    try:
        with engine.connect() as connection:
            hostname, port, read_only, server_uuid = connection.execute(select(text("@@hostname"), text("@@port"), text("@@read_only"), text("@@server_uuid"))).one()
        primary_uuids = set()
        for fragment in DatabaseFragment:
            with getEngine(fragment).connect() as connection:
                primary_uuids.add(str(connection.scalar(text("SELECT @@server_uuid"))))
        configured = (engine.url.host, engine.url.port)
        primaries = {(getEngine(fragment).url.host, getEngine(fragment).url.port) for fragment in DatabaseFragment}
        if configured in primaries or str(server_uuid) in primary_uuids:
            raise InvalidRequest("DBMS3 must be a distinct configured writable host")
        if int(read_only) != 0:
            raise InvalidRequest("DBMS3 is read-only and cannot receive the science replica")
        return configured
    except InvalidRequest:
        raise
    except Exception as error:
        raise ServiceUnavailable("The allowlisted DBMS3 endpoint is not reachable with configured credentials") from error


def scienceAids() -> list[str]:
    with openSession(DatabaseFragment.DBMS1) as session:
        return list(session.scalars(select(Article.aid).where(Article.category == "science")).all())


def copyRows(model, predicate, target) -> int:
    copied = 0
    with openSession(DatabaseFragment.DBMS1) as source:
        rows = source.scalars(select(model).where(predicate).execution_options(stream_results=True)).yield_per(500)
        batch = []
        for row in rows:
            batch.append({attribute.key: getattr(row, attribute.key) for attribute in model.__mapper__.column_attrs})
            if len(batch) == 500:
                copied += writeRows(target, model, batch)
                batch.clear()
        if batch:
            copied += writeRows(target, model, batch)
    return copied


def writeRows(target, model, rows: list[dict[str, object]]) -> int:
    with target.begin() as connection:
        statement = insert(model).values(rows)
        keys = [attribute.key for attribute in model.__mapper__.column_attrs if attribute.key != "id"]
        connection.execute(updateOnDuplicate(statement, model, keys))
    return len(rows)


def tableDigest(engine, model, predicate) -> tuple[int, str]:
    digest, count = hashlib.sha256(), 0
    with engine.connect() as connection:
        rows = connection.execute(select(model.__table__).where(predicate).order_by(model.__table__.c.aid).execution_options(stream_results=True)).mappings().yield_per(500)
        for row in rows:
            digest.update(json.dumps(dict(row), sort_keys=True, default=str, separators=(",", ":")).encode())
            count += 1
    return count, digest.hexdigest()


def registerDbms(host: str, port: int) -> None:
    with openSession(DatabaseFragment.DBMS1) as session, session.begin():
        row = session.get(DatabaseRegistry, "DBMS3")
        if row is None:
            row = DatabaseRegistry(dbms_id="DBMS3", hostname=host, port=port, role="SCIENCE_REPLICA", state="ACTIVE")
            session.add(row)
        else:
            row.hostname, row.port, row.state = host, port, "ACTIVE"
        session.flush()


def retireConfiguredDbms(dbms_id: str, dry_run: bool) -> dict[str, object]:
    if not _operation_lock.acquire(blocking=False):
        raise InvalidRequest("A DBMS administration operation is already running")
    try:
        return verifyRetirement(dbms_id, dry_run)
    finally:
        _operation_lock.release()


def verifyRetirement(dbms_id: str, dry_run: bool) -> dict[str, object]:
    if dbms_id != "DBMS3":
        raise InvalidRequest("DBMS1 and DBMS2 host required user/read/category fragments and cannot be retired")
    with openSession(DatabaseFragment.DBMS1) as session:
        row = session.get(DatabaseRegistry, dbms_id)
        if row is None or row.state != "ACTIVE":
            raise ResourceNotFound("No active DBMS3 registration exists")
        location = (row.hostname, row.port)
    engine = registeredTarget(row)
    validateExpansionTarget(engine)
    source = tableDigest(getEngine(DatabaseFragment.DBMS1), Article, Article.category == "science")
    target = tableDigest(engine, Article, Article.category == "science")
    source_aggregates = tableDigest(getEngine(DatabaseFragment.DBMS1), BeRead, BeRead.aid.in_(scienceAids()))
    target_aggregates = tableDigest(engine, BeRead, BeRead.aid.in_(scienceAids()))
    safe = source == target and source_aggregates == target_aggregates
    result = {"dbms_id": dbms_id, "dry_run": dry_run, "safe_to_retire": safe, "verified_articles": source[0], "verified_aggregates": source_aggregates[0], "replica_matches": safe, "source_preserved": True, "server_or_volume_deleted": False}
    if not safe:
        _sync_failed.set()
        raise InvalidRequest("DBMS3 differs from DBMS1. Replicate data before removing DBMS3.")
    if not dry_run:
        with openSession(DatabaseFragment.DBMS1) as session, session.begin():
            row = session.get(DatabaseRegistry, dbms_id)
            row.state = "RETIRED"
    result.update({"state": "SIMULATED" if dry_run else "RETIRED", "location": {"host": location[0], "port": location[1]}})
    return result


def listRegisteredDbms() -> list[dict[str, object]]:
    with openSession(DatabaseFragment.DBMS1) as session:
        rows = list(session.scalars(select(DatabaseRegistry).order_by(DatabaseRegistry.dbms_id)).all())
    return [{"dbms_id": row.dbms_id, "host": row.hostname, "port": row.port, "role": row.role, "state": row.state, "registered_at": row.registered_at, "updated_at": row.updated_at} for row in rows]
