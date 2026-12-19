# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : reconciliation.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Saturday December 19 2026
#
# ===========================================================================

from sqlalchemy import select
from backend.core.errors import InvalidRequest
from backend.db.connection import openClinicalSessions, openGlobalSession
from backend.db.course_models import Article
from backend.db.models import HdfsContentChecksum
from backend.storage import storage


def articlePaths(aid: str, text_path: str | None, images: object, video_path: str | None) -> set[str]:
    names = [text_path, video_path]
    if isinstance(images, list):
        names.extend(item for item in images if isinstance(item, str))
    return {f"/articles/article{aid}/{name}" for name in names if name}


def collectReferences() -> set[str]:
    references: set[str] = set()
    with openClinicalSessions() as (dbms1, dbms2):
        for session in (dbms1, dbms2):
            rows = session.execute(select(Article.aid, Article.text, Article.image, Article.video)).all()
            for aid, text_path, images, video_path in rows:
                references.update(articlePaths(aid, text_path, images, video_path))
    return references


def inspectReconciliation() -> dict[str, object]:
    references = collectReferences()
    inventory = storage.listFilesWithStatus("/articles")
    with openGlobalSession() as session:
        checksums = {row.hdfs_path: row for row in session.scalars(select(HdfsContentChecksum)).all()}
    paths = references | inventory.keys() | checksums.keys()
    missing = sorted(path for path in references if path not in inventory)
    unreferenced = sorted(path for path in inventory if path not in references)
    mismatched = []
    unverified = []
    for path in sorted(paths & inventory.keys()):
        record = checksums.get(path)
        if record is None:
            if path in references:
                unverified.append(path)
            continue
        actual = storage.fileChecksum(path)
        if inventory[path]["length"] != record.file_length or actual["algorithm"] != record.hdfs_checksum_algorithm or actual["bytes"] != record.hdfs_checksum_bytes:
            mismatched.append(path)
    return {"mode": "simulation", "references": len(references), "hdfs_files": len(inventory), "missing": missing, "unreferenced": unreferenced, "checksum_mismatches": mismatched, "without_checksum_record": unverified, "repairable_actions": ["delete_orphan"], "note": "Missing files and checksum mismatches require a trusted source file; this report does not overwrite them."}


def deleteConfirmedOrphan(path: str, confirm: bool) -> dict[str, object]:
    if not confirm:
        raise InvalidRequest("Set confirm=true for this exact orphan path")
    if not path.startswith("/articles/") or ".." in path.split("/"):
        raise InvalidRequest("Only a normalized path under /articles can be repaired")
    report = inspectReconciliation()
    if path not in report["unreferenced"]:
        raise InvalidRequest("The path is no longer an unreferenced HDFS file")
    storage.delete(path)
    with openGlobalSession() as session, session.begin():
        row = session.get(HdfsContentChecksum, path)
        if row is not None:
            session.delete(row)
    return {"state": "orphan_deleted", "path": path, "confirmed": True}
