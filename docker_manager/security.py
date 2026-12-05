# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : security.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

import hmac
import os
import re
import threading
import time
from fastapi import HTTPException
from docker_manager.config import NODE_PATTERN, maxDataNodes, operationLockSeconds
from docker_manager.schemas import OperationRequest

_operation_lock = threading.Lock()
_active_operation: str | None = None
_active_operation_until = 0.0


def authenticate(token: str | None) -> None:
    expected = os.getenv("DOCKER_MANAGER_TOKEN", "")
    if len(expected) < 32 or token is None or not hmac.compare_digest(expected, token):
        raise HTTPException(status_code=401, detail="Manager authentication failed")


def nodeNumber(node_id: str) -> int:
    match = NODE_PATTERN.fullmatch(node_id)
    if match is None or int(match.group(1)) > maxDataNodes():
        raise HTTPException(status_code=422, detail="Unknown DataNode identifier")
    return int(match.group(1))


def requireOperation(operation_id: str | None) -> None:
    global _active_operation
    with _operation_lock:
        if _active_operation and time.monotonic() >= _active_operation_until:
            _active_operation = None
        if not operation_id or operation_id != _active_operation:
            raise HTTPException(status_code=409, detail="No matching cluster operation lock is held")


def acquireOperation(payload: OperationRequest, token: str | None) -> dict[str, str]:
    global _active_operation, _active_operation_until
    authenticate(token)
    if not re.fullmatch(r"[0-9a-f]{32}", payload.operation_id):
        raise HTTPException(status_code=422, detail="Invalid operation identifier")
    with _operation_lock:
        if _active_operation is not None and time.monotonic() < _active_operation_until:
            raise HTTPException(status_code=409, detail="Another cluster operation is active")
        _active_operation = payload.operation_id
        _active_operation_until = time.monotonic() + operationLockSeconds()
    return {"status": "locked"}


def releaseOperation(payload: OperationRequest, token: str | None) -> dict[str, str]:
    global _active_operation, _active_operation_until
    authenticate(token)
    with _operation_lock:
        if _active_operation != payload.operation_id:
            raise HTTPException(status_code=409, detail="Operation does not own the cluster lock")
        _active_operation = None
        _active_operation_until = 0
    return {"status": "released"}
