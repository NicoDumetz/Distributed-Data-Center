# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : bulk_loader.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

import csv
from collections import defaultdict
import math
import sys
import hashlib
import logging
from pathlib import Path, PurePosixPath
import re
import time
from sqlalchemy import select
from sqlalchemy.dialects.mysql import insert
from backend.core.errors import InvalidRequest, ServiceUnavailable
from backend.db.connection import openSession
from backend.db.course_models import Article, Read, User
from backend.db.sharding import DatabaseFragment, articleFragments, readFragment, selectUserFragment
from backend.db.upserts import updateOnDuplicate
from backend.db.repositories.hdfs_checksums import getHdfsChecksum, saveHdfsChecksum
from backend.db.repositories.article_aids import registerImportedArticles
from backend.db.repositories.user_uids import registerImportedUserUid, releaseUserUid
from backend.db.repositories.bulk_loads import acquireLoadLock, loadStatus, releaseLoadLock, saveLoadState
from backend.core.config import loadSettings
from backend.services.dbms_admin import syncActiveReplica
from backend.storage import storage

logger = logging.getLogger(__name__)
SQL_TABLES = {
    "users": {"file": "user.sql", "table": "user", "columns": ("timestamp", "id", "uid", "name", "gender", "email", "phone", "dept", "grade", "language", "region", "role", "preferTags", "obtainedCredits"), "model": User},
    "articles": {"file": "article.sql", "table": "article", "columns": ("timestamp", "id", "aid", "title", "category", "abstract", "articleTags", "authors", "language", "text", "image", "video"), "model": Article},
    "reads": {"file": "user_read.sql", "table": "user_read", "columns": ("timestamp", "id", "uid", "aid", "readTimeLength", "agreeOrNot", "commentOrNot", "shareOrNot", "commentDetail"), "model": Read},
}
UPDATE_FIELDS = {
    "users": ("timestamp", "name", "gender", "email", "phone", "dept", "grade", "language", "region", "role", "prefer_tags", "obtained_credits"),
    "articles": ("timestamp", "title", "category", "abstract", "article_tags", "authors", "language", "text", "image", "video"),
    "reads": ("timestamp", "uid", "aid", "read_time_length", "aggree_or_not", "comment_or_not", "comment_detail", "share_or_not"),
}


def loadIdentity(generator_dir: Path) -> tuple[str, str]:
    generator_dir = generator_dir.resolve()
    manifest = hashlib.sha256()
    for name in ("user.sql", "article.sql", "user_read.sql"):
        source = generator_dir / name
        if not source.is_file():
            raise InvalidRequest(f"Missing generator output: {name}")
        stat = source.stat()
        manifest.update(f"{source.name}:{stat.st_size}:{stat.st_mtime_ns}\n".encode())
    for _, row in readGeneratorSql(generator_dir / "article.sql", "article", SQL_TABLES["articles"]["columns"]):
        root = (generator_dir / "articles" / f"article{row['aid']}").resolve()
        for name in articleFilenames(row):
            source = (root / Path(*PurePosixPath(name).parts)).resolve()
            if not source.is_relative_to(root) or not source.is_file():
                manifest.update(f"missing:{row['aid']}:{name}\n".encode())
                continue
            stat = source.stat()
            manifest.update(f"{row['aid']}:{name}:{stat.st_size}:{stat.st_mtime_ns}\n".encode())
    encoded = manifest.hexdigest()
    return encoded[:64], encoded


def loadGeneratedDataset(generator_dir: Path, batch_size: int = 500, max_file_bytes: int = 128 * 1024 * 1024, load_id: str | None = None, checkpoint_files: int = 100, checkpoint_seconds: float = 10.0) -> dict[str, object]:
    if checkpoint_files < 1 or not math.isfinite(checkpoint_seconds) or checkpoint_seconds <= 0:
        raise InvalidRequest("checkpoint-files and checkpoint-seconds must be positive")
    if batch_size < 1 or batch_size > 5000 or max_file_bytes < 1:
        raise InvalidRequest("batch-size must be 1-5000 and max-file-bytes must be positive")
    generator_dir = generator_dir.resolve()
    storage.waitForSafeModeExit()
    automatic_id, manifest = loadIdentity(generator_dir)
    load_id = load_id or automatic_id
    if load_id != automatic_id:
        raise InvalidRequest("Load ID must match the current source dataset identity")
    lock = acquireLoadLock(load_id)
    try:
        existing = loadStatus(load_id)
        checkpoint = dict(existing["checkpoint"]) if existing else {"completed_tables": [], "completed_content": [], "stage": "starting"}
        if existing and existing["status"] == "completed":
            checkpoint["completed_tables"] = []
            checkpoint["sql_lines"] = {}
        checkpoint["source_key"] = hashlib.sha256(str(generator_dir).encode()).hexdigest()
        saveLoadState(load_id, manifest, checkpoint, "running")
        return runGeneratedDataset(generator_dir, batch_size, max_file_bytes, load_id, manifest, checkpoint, checkpoint_files, checkpoint_seconds)
    except Exception as error:
        original = getattr(error, "orig", error)
        args = getattr(original, "args", ())
        errno = args[0] if args and isinstance(args[0], int) else None
        logger.error("Bulk load stopped: type=%s mysql_errno=%s", type(error).__name__, errno)
        try:
            status = loadStatus(load_id)
            saved = status["checkpoint"] if status else {"completed_tables": [], "completed_content": [], "stage": "starting"}
            saveLoadState(load_id, manifest, dict(saved), "failed", error_type=type(error).__name__)
        except Exception as tracking_error:
            original = getattr(tracking_error, "orig", tracking_error)
            args = getattr(original, "args", ())
            logger.error("Could not persist failed load status: type=%s mysql_errno=%s",
                         type(tracking_error).__name__, args[0] if args and isinstance(args[0], int) else None)
        raise
    finally:
        failing = sys.exc_info()[0] is not None
        try:
            releaseLoadLock(lock, load_id)
        except Exception:
            if not failing:
                raise
            logger.error("Could not release bulk load lock while handling the original failure")



def runGeneratedDataset(generator_dir: Path, batch_size: int, max_file_bytes: int, load_id: str, manifest: str, checkpoint: dict[str, object], checkpoint_files: int = 100, checkpoint_seconds: float = 10.0) -> dict[str, object]:
    user_regions = loadUserRegionMap(generator_dir / "user.sql")
    report: dict[str, object] = {"rows_read": defaultdict(int), "rows_written": defaultdict(int), "placements": defaultdict(int), "replicated_rows": 0, "rows_skipped": 0, "rows_failed": 0, "files_uploaded": 0, "files_skipped": 0, "files_failed": 0, "content_failures": [], "errors": [], "user_regions": user_regions, "ready_article_aids": set()}
    for name, config in SQL_TABLES.items():
        source = generator_dir / str(config["file"])
        if not source.is_file():
            raise InvalidRequest(f"Missing generator output: {source.name}")
        if name in checkpoint.get("completed_tables", []):
            if name == "articles":
                report["ready_article_aids"].update(row["aid"] for _, row in readGeneratorSql(source, "article", config["columns"]))
                uploadArticleContents(generator_dir, source, max_file_bytes, report, load_id, manifest, checkpoint, checkpoint_files, checkpoint_seconds)
            continue
        checkpoint["stage"] = f"loading {name}"
        saveLoadState(load_id, manifest, checkpoint, "running")
        failures_before = int(report["rows_failed"])
        committed_line = int(checkpoint.get("sql_lines", {}).get(name, 0))
        if name == "articles" and committed_line:
            report["ready_article_aids"].update(row["aid"] for number, row in readGeneratorSql(source, "article", config["columns"]) if number <= committed_line)
        batch: list[dict[str, object]] = []
        for line_number, source_row in readGeneratorSql(source, str(config["table"]), config["columns"]):
            if line_number <= committed_line:
                continue
            report["rows_read"][name] += 1
            try:
                record = normalizeGeneratorRow(name, source_row, user_regions)
                if name == "users":
                    registerImportedUserUid(str(record["uid"]), str(record["region"]))
                batch.append(record)
                if len(batch) >= batch_size:
                    flushGeneratorBatch(name, batch, config["model"], report)
            except Exception as error:
                report["rows_failed"] += 1
                report["errors"].append(errorRow(source.name, line_number, source_row, error))
                if len(report["errors"]) >= 100:
                    raise InvalidRequest("Generator import stopped after 100 invalid rows") from error
            if not batch and int(report["rows_failed"]) == failures_before:
                checkpoint.setdefault("sql_lines", {})[name] = line_number
                saveLoadState(load_id, manifest, checkpoint, "running")
        if batch:
            flushGeneratorBatch(name, batch, config["model"], report)
        if int(report["rows_failed"]) == failures_before:
            checkpoint["completed_tables"] = sorted(set(checkpoint.get("completed_tables", [])) | {name})
            checkpoint["stage"] = f"completed {name}"
            saveLoadState(load_id, manifest, checkpoint, "running")
        if name == "articles":
            syncActiveReplica()
            uploadArticleContents(generator_dir, source, max_file_bytes, report, load_id, manifest, checkpoint, checkpoint_files, checkpoint_seconds)
    report["rows_read"] = dict(report["rows_read"])
    report["rows_written"] = dict(report["rows_written"])
    report["placements"] = dict(report["placements"])
    report.pop("user_regions")
    report.pop("ready_article_aids")
    report["load_id"], report["status"], report["checkpoint"] = load_id, "completed" if not report["rows_failed"] and not report["files_failed"] else "failed", checkpoint
    saveLoadState(load_id, manifest, checkpoint, str(report["status"]), summarizeLoadReport(report), "ImportErrors" if report["status"] == "failed" else None)
    return report


def summarizeLoadReport(report: dict[str, object]) -> dict[str, object]:
    summary = {key: report[key] for key in ("load_id", "status", "rows_read", "rows_written", "placements", "replicated_rows", "rows_skipped", "rows_failed", "files_uploaded", "files_skipped", "files_failed")}
    summary["error_count"] = len(report.get("errors", [])) + len(report.get("content_failures", []))
    return summary


def readGeneratorSql(path: Path, table_name: str, columns: tuple[str, ...]):
    marker, found = f"INSERT INTO `{table_name}` VALUES", False
    with path.open(encoding="utf-8", newline="") as stream:
        for line_number, line in enumerate(stream, 1):
            if not found:
                found = line.strip() == marker
                continue
            raw = line.strip()
            if not raw:
                continue
            if raw.startswith("UNLOCK TABLES"):
                break
            if not raw.startswith("(") or raw[-1:] not in {",", ";"}:
                raise InvalidRequest(f"Malformed generator SQL tuple at {path.name}:{line_number}")
            values = raw[1:-1].rstrip()
            if not values.endswith(")"):
                raise InvalidRequest(f"Malformed generator SQL tuple at {path.name}:{line_number}")
            values = values[:-1]
            try:
                fields = next(csv.reader([values], delimiter=",", quotechar='"', doublequote=True, skipinitialspace=True, strict=True))
            except (csv.Error, StopIteration) as error:
                raise InvalidRequest(f"Malformed generator SQL fields at {path.name}:{line_number}") from error
            if len(fields) != len(columns):
                raise InvalidRequest(f"Expected {len(columns)} columns at {path.name}:{line_number}, received {len(fields)}")
            yield line_number, dict(zip(columns, fields, strict=True))
    if not found:
        raise InvalidRequest(f"No INSERT INTO `{table_name}` VALUES block found in {path.name}")


def loadUserRegionMap(source: Path) -> dict[str, str]:
    regions = {}
    for _, row in readGeneratorSql(source, "user", SQL_TABLES["users"]["columns"]):
        regions[row["uid"]] = normalizeRegion(row["region"])
    return regions


def normalizeGeneratorRow(table: str, row: dict[str, str], user_regions: dict[str, str]) -> dict[str, object]:
    validateGeneratorIdentity(row["id"], row["timestamp"])
    if table == "users":
        return {"id": row["id"], "timestamp": row["timestamp"], "uid": row["uid"], "name": row["name"], "gender": row["gender"] or None, "email": row["email"] or None, "phone": row["phone"] or None, "dept": row["dept"] or None, "grade": row["grade"] or None, "language": row["language"] or None, "region": normalizeRegion(row["region"]), "role": row["role"] or None, "prefer_tags": row["preferTags"] or None, "obtained_credits": parseOptionalInt(row["obtainedCredits"])}
    if table == "articles":
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", row["aid"]) or row["category"] not in {"science", "technology"}:
            raise InvalidRequest("Generator article ID or category is invalid")
        return {"id": row["id"], "timestamp": row["timestamp"], "aid": row["aid"], "title": row["title"], "category": row["category"], "abstract": row["abstract"] or None, "article_tags": row["articleTags"] or None, "authors": row["authors"] or None, "language": row["language"] or None, "text": row["text"] or None, "image": splitImageNames(row["image"]), "video": row["video"] or None}
    if row["uid"] not in user_regions:
        raise InvalidRequest(f"Read references unknown User uid {row['uid']}")
    return {"id": row["id"], "timestamp": row["timestamp"], "uid": row["uid"], "aid": row["aid"], "read_time_length": parseOptionalInt(row["readTimeLength"]), "aggree_or_not": parseGeneratorBool(row["agreeOrNot"]), "comment_or_not": parseGeneratorBool(row["commentOrNot"]), "share_or_not": parseGeneratorBool(row["shareOrNot"]), "comment_detail": row["commentDetail"] or None}


def normalizeRegion(region: str) -> str:
    if region == "Hong Kong":
        return "HongKong"
    if region not in {"Beijing", "HongKong"}:
        raise InvalidRequest("Generator region must be Beijing or Hong Kong")
    return region


def validateGeneratorIdentity(source_id: str, timestamp: str) -> None:
    if not source_id or len(source_id) > 160 or not re.fullmatch(r"\d{13,14}", timestamp):
        raise InvalidRequest("Generator row ID or epoch-millisecond timestamp is invalid")


def parseOptionalInt(value: str) -> int | None:
    return int(value) if value else None


def parseGeneratorBool(value: str) -> bool:
    if value not in {"0", "1"}:
        raise InvalidRequest("Generator boolean values must be 0 or 1")
    return value == "1"


def splitImageNames(value: str) -> list[str]:
    names = [name for name in value.split(",") if name]
    if len(names) != len(set(names)):
        raise InvalidRequest("Generator row repeats an image filename")
    return names


def flushGeneratorBatch(name: str, batch: list[dict[str, object]], model, report: dict[str, object]) -> None:
    if name == "articles":
        try:
            registerImportedArticles(batch)
        except Exception as error:
            report["rows_failed"] += len(batch)
            report["errors"].append({"table": name, "row_count": len(batch), "state": "RESERVATION_FAILED", "error": type(error).__name__})
            logger.exception("Article ID reservation failed")
            batch.clear()
            return
    grouped: dict[DatabaseFragment, list[dict[str, object]]] = defaultdict(list)
    identical_copies: dict[tuple[object, ...], int] = defaultdict(int)
    target_counts: dict[tuple[object, ...], int] = defaultdict(int)
    for row in batch:
        fragment = selectUserFragment(str(row["region"])) if name == "users" else readFragment(userRegionFor(report, str(row["uid"]))) if name == "reads" else articleFragments(str(row["category"]))[0]
        grouped[fragment].append(row)
        target_counts[recordKey(model, row)] += 1
        if name == "articles" and row["category"] == "science":
            grouped[DatabaseFragment.DBMS2].append(row)
            target_counts[recordKey(model, row)] += 1
    for fragment, rows in grouped.items():
        try:
            with openSession(fragment) as session, session.begin():
                keys = [column.key for column in model.__mapper__.primary_key]
                identities = {recordKey(model, row) for row in rows}
                existing = session.scalars(select(model).where(getattr(model, keys[0]).in_([identity[0] for identity in identities]))).all()
                current = {recordKey(model, {key: getattr(item, key) for key in keys}): item for item in existing}
                for row in rows:
                    saved = current.get(recordKey(model, row))
                    if saved is not None and all(getattr(saved, key) == value for key, value in row.items()):
                        identical_copies[recordKey(model, row)] += 1
                statement = insert(model).values(rows)
                session.execute(updateOnDuplicate(statement, model, UPDATE_FIELDS[name]))
        except Exception as error:
            report["rows_failed"] += len(batch)
            report["errors"].append({"table": name, "fragment": fragment.value, "row_count": len(rows), "state": "FAILED_OR_PARTIAL", "error": type(error).__name__})
            logger.exception("Generator batch write failed for %s on %s", name, fragment.value)
            if name == "users":
                for row in batch:
                    releaseUserUid(str(row["uid"]))
            batch.clear()
            return
        report["placements"][fragment.value] += len(rows)
        if name == "articles" and fragment is DatabaseFragment.DBMS2:
            report["replicated_rows"] += sum(row["category"] == "science" for row in rows)
    if name == "articles":
        report["ready_article_aids"].update(str(row["aid"]) for row in batch)
    skipped = sum(identical_copies[key] == target_counts[key] for key in target_counts)
    report["rows_skipped"] += skipped
    written = len(batch) - skipped
    if written:
        report["rows_written"][name] += written
    batch.clear()


def recordKey(model, row: dict[str, object]) -> tuple[object, ...]:
    return tuple(row[column.key] for column in model.__mapper__.primary_key)


def userRegionFor(report: dict[str, object], uid: str) -> str:
    regions = report.get("user_regions")
    if not isinstance(regions, dict) or uid not in regions:
        raise InvalidRequest(f"Read references unknown User uid {uid}")
    return str(regions[uid])


def uploadArticleContents(generator_dir: Path, source: Path, max_file_bytes: int, report: dict[str, object], load_id: str, manifest: str, checkpoint: dict[str, object], checkpoint_files: int = 100, checkpoint_seconds: float = 10.0) -> None:
    pending = 0
    last_saved = time.monotonic()
    completed = set(checkpoint.get("completed_content", []))
    for line_number, row in readGeneratorSql(source, "article", SQL_TABLES["articles"]["columns"]):
        names = articleFilenames(row)
        if row["aid"] not in report["ready_article_aids"]:
            report["files_skipped"] += len(names)
            report["content_failures"].append({"line": line_number, "aid": row.get("aid"), "sql_state": "FAILED_OR_PARTIAL", "hdfs_state": "NOT_STARTED"})
            continue
        for name in names:
            content_path = f"/articles/article{row['aid']}/{PurePosixPath(name).as_posix()}"
            if content_path in completed:
                report["files_skipped"] += 1
                continue
            try:
                state = uploadArticleFile(generator_dir, row["aid"], name, max_file_bytes)
                report["files_uploaded" if state == "UPLOADED" else "files_skipped"] += 1
                completed.add(content_path)
            except Exception as error:
                report["files_failed"] += 1
                report["content_failures"].append({"line": line_number, "aid": row.get("aid"), "filename": name, "sql_state": "WRITTEN_OR_PARTIAL", "hdfs_state": "FAILED", "error": type(error).__name__})
                logger.exception("Article content transfer failed for aid %s", row.get("aid"))
            else:
                pending += 1
            # SQL checkpoint errors must abort the load, not masquerade as HDFS failures.
            if pending and (pending >= checkpoint_files or time.monotonic() - last_saved >= checkpoint_seconds):
                checkpoint["completed_content"] = sorted(completed)
                checkpoint["stage"] = f"verified {len(completed)} HDFS files"
                saveLoadState(load_id, manifest, checkpoint, "running")
                pending, last_saved = 0, time.monotonic()
    if pending:
        checkpoint["completed_content"] = sorted(completed)
        checkpoint["stage"] = f"verified {len(completed)} HDFS files"
        saveLoadState(load_id, manifest, checkpoint, "running")


def articleFilenames(row: dict[str, str]) -> list[str]:
    return [name for name in (row["text"], *splitImageNames(row["image"]), row["video"]) if name]


def uploadArticleFile(generator_dir: Path, aid: str, name: str, max_file_bytes: int) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", aid):
        raise InvalidRequest("Generator article ID is not a safe HDFS folder name")
    relative = PurePosixPath(name)
    if relative.is_absolute() or any(part in {"", ".", ".."} for part in relative.parts) or "\\" in name:
        raise InvalidRequest("Generator content filename is not a safe relative path")
    root = (generator_dir / "articles" / f"article{aid}").resolve()
    source = (root / Path(*relative.parts)).resolve()
    if not source.is_relative_to(root) or not source.is_file():
        raise InvalidRequest("A generated article content file is missing")
    source_sha256, source_length = hashSource(source, max_file_bytes)
    if source_length > max_file_bytes:
        raise InvalidRequest("Generated content exceeds max-file-bytes")
    path = f"/articles/article{aid}/{relative.as_posix()}"
    if len(path) > 768:
        raise InvalidRequest("Generated HDFS path exceeds the checksum registry limit")
    present = retryHdfs(lambda: storage.exists(path))
    previous = getHdfsChecksum(path) if present else None
    if present:
        length = retryHdfs(lambda: storage.fileLength(path))
        if previous and length == source_length and previous.source_sha256 == source_sha256 and previous.file_length == length:
            checksum = retryHdfs(lambda: storage.fileChecksum(path))
            if previous.hdfs_checksum_algorithm == checksum["algorithm"] and previous.hdfs_checksum_bytes == checksum["bytes"]:
                return "SKIPPED"
    def writeAndVerify() -> dict[str, str]:
        storage.mkdirs(path.rsplit("/", 1)[0])
        storage.put(path, source.read_bytes())
        actual_length = storage.fileLength(path)
        actual_checksum = storage.fileChecksum(path)
        if actual_length != source_length:
            raise ServiceUnavailable("HDFS file length differs after upload")
        return actual_checksum
    checksum = retryHdfs(writeAndVerify)
    saveHdfsChecksum(path, source_sha256, source_length, checksum)
    return "UPLOADED"


def hashSource(path: Path, max_file_bytes: int) -> tuple[str, int]:
    digest, total = hashlib.sha256(), 0
    with path.open("rb") as source:
        while chunk := source.read(1024 * 1024):
            total += len(chunk)
            if total > max_file_bytes:
                raise InvalidRequest("Generated content exceeds max-file-bytes")
            digest.update(chunk)
    return digest.hexdigest(), total


def retryHdfs(operation):
    settings = loadSettings()
    for attempt in range(settings.hdfs_retry_attempts):
        try:
            return operation()
        except ServiceUnavailable:
            if attempt + 1 == settings.hdfs_retry_attempts:
                raise
            time.sleep(settings.hdfs_retry_backoff_seconds * (2 ** attempt))


def errorRow(filename: str, line_number: int, row: dict[str, str], error: Exception) -> dict[str, object]:
    return {"file": filename, "line": line_number, "record_id": row.get("id", row.get("uid", row.get("aid"))), "state": "FAILED", "error": type(error).__name__}
