# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : main.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Saturday December 05 2026
#
# ===========================================================================

from fastapi import FastAPI

from backend.api import router
from backend.api.audit_middleware import registerAuditMiddleware
from backend.api.exception_handlers import registerExceptionHandlers

app = FastAPI(
    title="Distributed Data Center API",
    description="Educational mini-PACS for synthetic or anonymized data. Catalogue routes require authentication; health and login routes are public. This API is not suitable for real patient data.",
    openapi_tags=[
        {"name": "health", "description": "Public liveness, readiness and WebHDFS availability"},
        {"name": "auth", "description": "Public login and authenticated current-user profile"},
        {"name": "users", "description": "ADMIN-only account administration"},
        {"name": "patients", "description": "Authenticated patient catalogue; writes require ADMIN"},
        {"name": "studies", "description": "Authenticated examination catalogue; writes require ADMIN"},
        {"name": "series", "description": "Authenticated series catalogue; writes require ADMIN"},
        {"name": "instances", "description": "Authenticated import and download; deletion requires ADMIN"},
        {"name": "admin", "description": "ADMIN-only cluster, storage and account operations"},
    ],
)
app.include_router(router)
registerExceptionHandlers(app)
registerAuditMiddleware(app)
