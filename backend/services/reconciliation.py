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
# Created     : Sunday December 06 2026
#
# ===========================================================================

from datetime import datetime, timezone
from hashlib import sha256
import logging
from pathlib import PurePosixPath
from backend.core.errors import InvalidRequest
from backend.db.connection import openClinicalSessions, openPatientSession
from backend.db.models import Instance
from backend.db.repositories.instances import listAllWithIdentity, updateStorageState
from backend.schemas.operations import ReconcileIssue, ReconcileRequest, ReconcileResponse
from backend.storage import storage

logger = logging.getLogger(__name__)


def reconcileStorage(request: ReconcileRequest) -> ReconcileResponse:
    requested_ids = set(request.delete_orphan_ids)
    if any(len(value) != 64 or any(character not in "0123456789abcdef" for character in value) for value in requested_ids):
        raise InvalidRequest("delete_orphan_ids must contain lowercase SHA-256 identifiers")
    with openClinicalSessions() as sessions:
        rows = [row for session in sessions for row in listAllWithIdentity(session)]
    files = storage.listPacsFiles()
    referenced = {row[0].hdfs_path for row in rows}
    issues = []
    for instance, _study, issuer, code in rows:
        try:
            content = storage.readIfExists(instance.hdfs_path)
            issue = None if content is not None and sha256(content).hexdigest() == instance.sha256 and instance.storage_state == "STORED" else "missing" if content is None else "hash_mismatch" if sha256(content).hexdigest() != instance.sha256 else instance.storage_state.lower()
            if issue is None:
                continue
            action = "mark_stored" if content is not None and sha256(content).hexdigest() == instance.sha256 else "mark_failed"
            issues.append(ReconcileIssue(sop_instance_uid=instance.sop_instance_uid, issue=issue, action="would_" + action if request.dry_run else action))
            if not request.dry_run:
                with openPatientSession(issuer, code) as session, session.begin():
                    saved = session.get(Instance, instance.sop_instance_uid)
                    if saved is not None:
                        updateStorageState(session, saved, "STORED" if action == "mark_stored" else "FAILED")
        except Exception:
            logger.exception("Storage reconciliation failed for SOP Instance UID %s", instance.sop_instance_uid)
            issues.append(ReconcileIssue(sop_instance_uid=instance.sop_instance_uid, issue="check_failed", action="none"))
    orphans = {sha256(path.encode("utf-8")).hexdigest(): path for path in files - referenced}
    for identifier in sorted(requested_ids - orphans.keys()):
        issues.append(ReconcileIssue(object_id=identifier, issue="requested_orphan_not_found", action="refused"))
    for identifier, path in sorted(orphans.items()):
        can_delete = path.startswith("/pacs/") and ".." not in PurePosixPath(path).parts
        requested = identifier in requested_ids
        action = "would_delete" if request.dry_run and requested else "unreferenced" if not requested else "deleted" if can_delete else "refused_outside_managed_root"
        issues.append(ReconcileIssue(object_id=identifier, issue="orphan_file", action=action))
        if not request.dry_run and requested:
            try:
                if can_delete:
                    storage.delete(path)
            except Exception:
                logger.exception("Could not remove unreferenced HDFS object under /pacs")
                issues[-1].action = "delete_failed"
    return ReconcileResponse(dry_run=request.dry_run, checked_at=datetime.now(timezone.utc), issue_count=len(issues), issues=issues)
