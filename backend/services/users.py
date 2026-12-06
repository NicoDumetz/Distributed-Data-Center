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

from sqlalchemy.exc import IntegrityError
from backend.core.errors import AuthenticationFailed, DuplicateResource, InvalidRequest, ResourceNotFound
from backend.core.security import DUMMY_PASSWORD_HASH, createAccessToken, hashPassword, verifyPassword
from backend.db.connection import openGlobalSession
from backend.db.models import Account
from backend.db.repositories.users import countActiveAdmins, deleteUser as deleteUserRow, getUserById as findUserById, getUserByUsername, insertUser, listUsers as listUserRows, updateUser as updateUserRow
from backend.schemas.common import Page
from backend.schemas.users import UserCreate, UserResponse, UserUpdate
from backend.services.pagination import createPage, validatePage


def toUserResponse(user: Account) -> UserResponse:
    return UserResponse(username=user.username, role=user.role, is_active=user.is_active, created_at=user.created_at, updated_at=user.updated_at)


def authenticateUser(username: str, password: str) -> tuple[Account, str, int]:
    with openGlobalSession() as session:
        user = getUserByUsername(session, username)
        if user is None:
            verifyPassword(password, DUMMY_PASSWORD_HASH)
            raise AuthenticationFailed()
        if not verifyPassword(password, user.password_hash) or not user.is_active:
            raise AuthenticationFailed(audit_user_id=user.id)
        token, expires_in = createAccessToken(user.id)
        return user, token, expires_in


def getUserById(user_id: int) -> Account | None:
    with openGlobalSession() as session:
        return findUserById(session, user_id)


def createUser(payload: UserCreate) -> UserResponse:
    try:
        with openGlobalSession() as session, session.begin():
            user = insertUser(session, payload.username, hashPassword(payload.password), payload.role)
            return toUserResponse(user)
    except IntegrityError as error:
        raise DuplicateResource("Username already exists") from error


def listUserPage(offset: int, limit: int) -> Page[UserResponse]:
    validatePage(offset, limit)
    with openGlobalSession() as session:
        users, total = listUserRows(session, offset + limit)
    return createPage([toUserResponse(user) for user in users], total, offset, limit)


def updateUser(username: str, payload: UserUpdate, acting_user_id: int) -> UserResponse:
    values = payload.model_dump(exclude_unset=True)
    if not values:
        raise InvalidRequest("Provide at least one user field to update")
    if any(value is None for value in values.values()):
        raise InvalidRequest("User fields cannot be set to null")
    password = values.pop("password", None)
    if password is not None:
        values["password_hash"] = hashPassword(password)
    with openGlobalSession() as session, session.begin():
        user = getUserByUsername(session, username)
        if user is None:
            raise ResourceNotFound("User not found")
        if user.id == acting_user_id and (values.get("is_active") is False or values.get("role", user.role) != "ADMIN"):
            raise InvalidRequest("You cannot disable or demote your own account")
        remains_admin = values.get("is_active", user.is_active) and values.get("role", user.role) == "ADMIN"
        if user.is_active and user.role == "ADMIN" and not remains_admin and countActiveAdmins(session) <= 1:
            raise DuplicateResource("At least one active administrator must remain")
        updateUserRow(user, values)
        session.flush()
        session.refresh(user)
        return toUserResponse(user)


def deleteUser(username: str, acting_user_id: int) -> None:
    with openGlobalSession() as session, session.begin():
        user = getUserByUsername(session, username)
        if user is None:
            raise ResourceNotFound("User not found")
        if user.id == acting_user_id:
            raise InvalidRequest("You cannot delete your own account")
        if user.is_active and user.role == "ADMIN" and countActiveAdmins(session) <= 1:
            raise DuplicateResource("At least one active administrator must remain")
        deleteUserRow(session, user)
        session.flush()
