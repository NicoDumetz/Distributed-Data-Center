# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : user_uids.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Saturday December 19 2026
#
# ===========================================================================

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
import logging
from backend.core.errors import DuplicateResource, InvalidRequest, ServiceUnavailable
from backend.db.connection import openGlobalSession, openSession
from backend.db.course_models import User
from backend.db.models import UserUidRegistry, UserUidSequence
from backend.db.sharding import DatabaseFragment

logger = logging.getLogger(__name__)
MAX_NUMERIC_UID = 9223372036854775807


def reserveUserUid(uid: str | None, region: str) -> str:
    try:
        with openGlobalSession() as session, session.begin():
            sequence = lockSequence(session)
            reserved_uid = uid
            if reserved_uid is None:
                sequence.last_numeric_uid += 1
                reserved_uid = str(sequence.last_numeric_uid)
            else:
                advanceSequence(sequence, reserved_uid)
            session.add(UserUidRegistry(uid=reserved_uid, region=region))
            session.flush()
            return reserved_uid
    except IntegrityError as error:
        raise DuplicateResource("uid already exists") from error


def registerImportedUserUid(uid: str, region: str) -> None:
    with openGlobalSession() as session, session.begin():
        sequence = lockSequence(session)
        reservation = session.get(UserUidRegistry, uid)
        if reservation is not None:
            if reservation.region != region:
                raise InvalidRequest("Imported uid is already assigned to another region")
        else:
            session.add(UserUidRegistry(uid=uid, region=region))
            session.flush()
        advanceSequence(sequence, uid)


def lockSequence(session) -> UserUidSequence:
    sequence = session.scalar(select(UserUidSequence).where(UserUidSequence.id == 1).with_for_update())
    if sequence is None:
        raise ServiceUnavailable("The global user UID sequence is not initialized; apply database migrations")
    return sequence


def advanceSequence(sequence: UserUidSequence, uid: str) -> None:
    if uid.isdecimal() and len(uid) <= 19:
        sequence.last_numeric_uid = max(sequence.last_numeric_uid, min(int(uid), MAX_NUMERIC_UID))


def releaseUserUid(uid: str) -> None:
    try:
        if any(userUidExists(fragment, uid) for fragment in DatabaseFragment):
            return
        with openGlobalSession() as session, session.begin():
            session.execute(delete(UserUidRegistry).where(UserUidRegistry.uid == uid))
    except Exception:
        logger.exception("Could not release unused UID reservation")


def userUidExists(fragment: DatabaseFragment, uid: str) -> bool:
    with openSession(fragment) as session:
        return session.scalar(select(User.id).where(User.uid == uid).limit(1)) is not None
