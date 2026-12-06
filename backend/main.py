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
    description="Course data center for region-sharded users, category-sharded articles, user-local reads, and HDFS article content. The API is intended for synthetic course data.",
    openapi_tags=[
        {"name": "health", "description": "Public liveness, readiness and WebHDFS availability"},
        {"name": "auth", "description": "Public login and authenticated current-user profile"},
        {"name": "accounts", "description": "Technical application accounts, separate from course User rows"},
        {"name": "course catalog", "description": "Region and category sharded course data"},
        {"name": "derived data", "description": "ADMIN-only Be-Read and Popular-Rank computation"},
        {"name": "admin", "description": "ADMIN-only database and HDFS supervision and controlled operations"},
    ],
)
app.include_router(router)
registerExceptionHandlers(app)
registerAuditMiddleware(app)
