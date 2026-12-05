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
from backend.db.models import User


def getUserById(session: Session, user_id: int) -> User | None:
    return session.get(User, user_id)


def getUserByUsername(session: Session, username: str) -> User | None:
    return session.scalar(select(User).where(User.username == username))


def insertUser(session: Session, username: str, password_hash: str, role: str) -> User:
    user = User(username=username, password_hash=password_hash, role=role, is_active=True)
    session.add(user)
    session.flush()
    session.refresh(user)
    return user


def listUsers(session: Session, candidate_limit: int) -> tuple[list[User], int]:
    users = list(session.scalars(select(User).order_by(User.username).limit(candidate_limit)).all())
    total = session.scalar(select(func.count()).select_from(User)) or 0
    return users, total


def countActiveAdmins(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(User).where(User.role == "ADMIN", User.is_active.is_(True))) or 0


def updateUser(user: User, values: dict[str, object]) -> None:
    for name, value in values.items():
        setattr(user, name, value)


def deleteUser(session: Session, user: User) -> None:
    session.delete(user)
