# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : exception_handlers.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Saturday December 05 2026
#
# ===========================================================================

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from backend.core.errors import DuplicateResource, InvalidRequest, ResourceNotFound, ServiceUnavailable


def registerExceptionHandlers(app: FastAPI) -> None:
    app.add_exception_handler(ResourceNotFound, notFoundHandler)
    app.add_exception_handler(DuplicateResource, conflictHandler)
    app.add_exception_handler(InvalidRequest, invalidRequestHandler)
    app.add_exception_handler(ServiceUnavailable, unavailableHandler)


async def notFoundHandler(request: Request, error: ResourceNotFound) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": str(error)})


async def conflictHandler(request: Request, error: DuplicateResource) -> JSONResponse:
    return JSONResponse(status_code=409, content={"detail": str(error)})


async def invalidRequestHandler(request: Request, error: InvalidRequest) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(error)})


async def unavailableHandler(request: Request, error: ServiceUnavailable) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": str(error)})
