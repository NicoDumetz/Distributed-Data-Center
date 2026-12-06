# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : auth.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

from fastapi import APIRouter, Depends, Request
from backend.api.dependencies import getCurrentUser
from backend.core.errors import AuthenticationFailed
from backend.db.models import Account
from backend.schemas.auth import LoginRequest, TokenResponse
from backend.schemas.users import UserResponse
from backend.services.users import authenticateUser, toUserResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse, summary="Authenticate and obtain a bearer token", responses={401: {"description": "Invalid username or password"}, 503: {"description": "Authentication is not configured"}})
def login(payload: LoginRequest, request: Request) -> TokenResponse:
    try:
        user, token, expires_in = authenticateUser(payload.username, payload.password)
    except AuthenticationFailed as error:
        request.state.audit_user_id = error.audit_user_id
        raise
    request.state.user_id = user.id
    return TokenResponse(access_token=token, expires_in=expires_in)


@router.get("/me", response_model=UserResponse, summary="Get the current account")
def getCurrentProfile(user: Account = Depends(getCurrentUser)) -> UserResponse:
    return toUserResponse(user)
