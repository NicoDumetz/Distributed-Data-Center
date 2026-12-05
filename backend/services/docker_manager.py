# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : docker_manager.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from backend.core.config import loadSettings
from backend.core.errors import InvalidRequest, ServiceUnavailable


def callManager(path: str, method: str = "GET", payload: dict | None = None, operation_id: str | None = None) -> dict:
    settings = loadSettings()
    if len(settings.docker_manager_token) < 32:
        raise ServiceUnavailable("Docker manager is not configured")
    body = json.dumps(payload).encode() if payload is not None else None
    headers = {"X-Manager-Token": settings.docker_manager_token, "Content-Type": "application/json"}
    if operation_id:
        headers["X-Operation-ID"] = operation_id
    request = Request(f"{settings.docker_manager_url}{path}", data=body, headers=headers, method=method)
    try:
        with urlopen(request, timeout=settings.docker_manager_timeout) as response:
            return json.loads(response.read())
    except HTTPError as error:
        if error.code in {409, 422}:
            try:
                detail = json.loads(error.read()).get("detail")
            except (ValueError, AttributeError):
                detail = None
            raise InvalidRequest(detail or "Docker manager refused the operation") from error
        raise ServiceUnavailable("Docker manager request failed") from error
    except (URLError, TimeoutError, ValueError) as error:
        raise ServiceUnavailable("Docker manager is unavailable") from error


def listManagedNodes() -> dict:
    return callManager("/internal/nodes")


def listContainers() -> dict:
    return callManager("/internal/containers")


def startNode(node_id: str, operation_id: str) -> dict:
    return callManager(f"/internal/nodes/{node_id}/start", "POST", operation_id=operation_id)


def excludeNode(node_id: str, excluded: bool, operation_id: str) -> dict:
    return callManager(f"/internal/nodes/{node_id}/exclude", "POST", {"excluded": excluded}, operation_id)


def stopNode(node_id: str, operation_id: str) -> dict:
    return callManager(f"/internal/nodes/{node_id}/stop", "POST", operation_id=operation_id)


def acquireOperation(operation_id: str) -> None:
    callManager("/internal/operations/acquire", "POST", {"operation_id": operation_id})


def releaseOperation(operation_id: str) -> None:
    callManager("/internal/operations/release", "POST", {"operation_id": operation_id})
