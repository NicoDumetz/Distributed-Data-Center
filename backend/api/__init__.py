# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : __init__.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Saturday December 05 2026
#
# ===========================================================================

from fastapi import APIRouter
from backend.api.routes.auth import router as authRouter
from backend.api.routes.health import router as healthRouter
from backend.api.routes.users import router as usersRouter
from backend.api.routes.admin import router as adminRouter
from backend.api.routes.course_catalog import router as courseCatalogRouter
from backend.api.routes.derived import router as derivedRouter
from backend.api.routes.admin_monitoring import router as adminMonitoringRouter
from backend.api.routes.admin_migration import router as adminMigrationRouter

router = APIRouter()
router.include_router(healthRouter)
router.include_router(authRouter)
router.include_router(usersRouter)
router.include_router(courseCatalogRouter)
router.include_router(derivedRouter)
router.include_router(adminMonitoringRouter)
router.include_router(adminMigrationRouter)
router.include_router(adminRouter)
