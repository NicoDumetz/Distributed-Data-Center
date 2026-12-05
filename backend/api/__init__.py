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
from backend.api.routes.patients import router as patientsRouter
from backend.api.routes.health import router as healthRouter
from backend.api.routes.instances import router as instancesRouter
from backend.api.routes.series import router as seriesRouter
from backend.api.routes.studies import router as studiesRouter
from backend.api.routes.users import router as usersRouter
from backend.api.routes.admin import router as adminRouter

router = APIRouter()
router.include_router(healthRouter)
router.include_router(authRouter)
router.include_router(usersRouter)
router.include_router(patientsRouter)
router.include_router(studiesRouter)
router.include_router(seriesRouter)
router.include_router(instancesRouter)
router.include_router(adminRouter)
