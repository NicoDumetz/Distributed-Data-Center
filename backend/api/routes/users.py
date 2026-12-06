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

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.exc import IntegrityError
from backend.api.audit_middleware import hashAuditTarget
from backend.api.dependencies import requireRoles
from backend.core.errors import DuplicateResource
from backend.db.models import Account
from backend.schemas.common import Page
from backend.schemas.users import UserCreate, UserResponse, UserUpdate
from backend.services.users import createUser, deleteUser, listUserPage, updateUser

router = APIRouter(prefix="/accounts", tags=["accounts"], dependencies=[Depends(requireRoles("ADMIN"))])


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED, summary="Create an account", responses={409: {"description": "Username exists or last active administrator"}})
def createUserRoute(payload: UserCreate, request: Request) -> UserResponse:
    result = createUser(payload)
    request.state.audit_target_id = hashAuditTarget(result.username)
    return result


@router.get("", response_model=Page[UserResponse], summary="List accounts")
def listUsersRoute(offset: int = Query(default=0, ge=0, le=10000), limit: int = Query(default=20, ge=1, le=100)) -> Page[UserResponse]:
    return listUserPage(offset, limit)


@router.put("/{username}", response_model=UserResponse, summary="Update an account", responses={404: {"description": "User not found"}, 409: {"description": "At least one active administrator must remain"}})
def updateUserRoute(username: str, payload: UserUpdate, actor: Account = Depends(requireRoles("ADMIN"))) -> UserResponse:
    try:
        return updateUser(username, payload, actor.id)
    except IntegrityError as error:
        raise DuplicateResource("User update violates an account constraint") from error


@router.delete("/{username}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete an account", responses={404: {"description": "User not found"}, 409: {"description": "At least one active administrator must remain"}})
def deleteUserRoute(username: str, response: Response, actor: Account = Depends(requireRoles("ADMIN"))) -> Response:
    deleteUser(username, actor.id)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response
