# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : test_security.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

import pytest
from fastapi import HTTPException
from starlette.requests import Request
from backend.api.dependencies import getCurrentUser
from backend.api.dependencies import requireRoles
from backend.core.security import InvalidToken, createAccessToken, hashPassword, readAccessToken, verifyPassword


def test_passwordHashIsSaltedAndVerifiable():
    first, second = hashPassword("long-demo-password"), hashPassword("long-demo-password")
    assert first != second
    assert verifyPassword("long-demo-password", first)
    assert not verifyPassword("wrong-password", first)
    assert "long-demo-password" not in first


def test_signedTokenRejectsExpiration(monkeypatch):
    monkeypatch.setenv("AUTH_JWT_SECRET", "local-unit-test-signing-key-at-least-32")
    token, _ = createAccessToken(42)
    assert readAccessToken(token) == 42
    with pytest.raises(InvalidToken):
        readAccessToken(token, now=9999999999)


def test_tokenSignatureTamperingIsRejected(monkeypatch):
    monkeypatch.setenv("AUTH_JWT_SECRET", "local-unit-test-signing-key-at-least-32")
    token, _ = createAccessToken(42)
    with pytest.raises(InvalidToken):
        readAccessToken(token + "x")


def test_authenticationAndAdminRoleDependencies():
    request = Request({"type": "http", "headers": [], "method": "GET", "path": "/articles", "query_string": b"", "server": ("test", 80), "client": ("test", 1), "scheme": "http"})
    with pytest.raises(HTTPException) as missing:
        getCurrentUser(request, None)
    assert missing.value.status_code == 401
    check_admin = requireRoles("ADMIN")
    with pytest.raises(HTTPException) as forbidden:
        check_admin(type("UserStub", (), {"role": "RADIOLOGIST"})())
    assert forbidden.value.status_code == 403
    assert check_admin(type("UserStub", (), {"role": "ADMIN"})()).role == "ADMIN"
