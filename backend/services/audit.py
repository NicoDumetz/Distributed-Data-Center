# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : audit.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

import logging
from backend.db.connection import openGlobalSession
from backend.db.repositories.audit import insertAudit

logger = logging.getLogger(__name__)
ALLOWED_DETAIL_KEYS = {"method", "route", "status_code", "duration_ms", "error_type", "dry_run", "result", "operation", "node_id", "article_count", "read_count", "copies_created"}


def recordAudit(user_id: int | None, action: str, target_type: str | None, target_id: str | None, result: str, details: dict[str, object]) -> bool:
    safe_details = {key: value for key, value in details.items() if key in ALLOWED_DETAIL_KEYS}
    try:
        with openGlobalSession() as session, session.begin():
            insertAudit(session, user_id, action[:64], target_type[:64] if target_type else None, target_id[:128] if target_id else None, result[:16], safe_details)
        return True
    except Exception:
        logger.exception("Audit write failed for action %s", action[:64])
        return False
