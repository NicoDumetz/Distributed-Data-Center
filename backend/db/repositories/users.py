# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : users.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

from sqlalchemy import func, select
from sqlalchemy.orm import Session
from backend.db.models import Account


def getUserById(session: Session, user_id: int) -> Account | None:
    return session.get(Account, user_id)


def getUserByUsername(session: Session, username: str) -> Account | None:
    return session.scalar(select(Account).where(Account.username == username))


def insertUser(session: Session, username: str, password_hash: str, role: str) -> Account:
    user = Account(username=username, password_hash=password_hash, role=role, is_active=True)
    session.add(user)
    session.flush()
    session.refresh(user)
    return user


def listUsers(session: Session, candidate_limit: int) -> tuple[list[Account], int]:
    users = list(session.scalars(select(Account).order_by(Account.username).limit(candidate_limit)).all())
    total = session.scalar(select(func.count()).select_from(Account)) or 0
    return users, total


def countActiveAdmins(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(Account).where(Account.role == "ADMIN", Account.is_active.is_(True))) or 0


def updateUser(user: Account, values: dict[str, object]) -> None:
    for name, value in values.items():
        setattr(user, name, value)


def deleteUser(session: Session, user: Account) -> None:
    session.delete(user)
