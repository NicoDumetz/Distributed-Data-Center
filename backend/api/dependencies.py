# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : dependencies.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.exc import SQLAlchemyError
from backend.core.errors import ServiceUnavailable
from backend.core.security import InvalidToken, readAccessToken
from backend.db.models import Account
from backend.services.users import getUserById

bearerScheme = HTTPBearer(auto_error=False)


def getCurrentUser(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearerScheme)) -> Account:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Authentication required", headers={"WWW-Authenticate": "Bearer"})
    try:
        user_id = readAccessToken(credentials.credentials)
        user = getUserById(user_id)
    except InvalidToken as error:
        raise HTTPException(status_code=401, detail="Invalid or expired access token", headers={"WWW-Authenticate": "Bearer"}) from error
    except SQLAlchemyError as error:
        raise ServiceUnavailable("Authentication database is unavailable") from error
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="Invalid or inactive account", headers={"WWW-Authenticate": "Bearer"})
    request.state.user_id = user.id
    return user


def requireRoles(*roles: str):
    def checkRole(user: Account = Depends(getCurrentUser)) -> Account:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return user

    return checkRole
