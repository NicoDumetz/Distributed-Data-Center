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

from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
from backend.api import router
from backend.api.exception_handlers import registerExceptionHandlers

app = FastAPI(
    title="Distributed Data Center API",
    description="Local educational mini-PACS API for synthetic or anonymized data. These endpoints are not protected by authentication and are not suitable for real patient data.",
    openapi_tags=[
        {"name": "health", "description": "Backend and WebHDFS availability"},
        {"name": "patients", "description": "Patient identity and demographics"},
        {"name": "studies", "description": "Examination catalogue"},
        {"name": "series", "description": "DICOM series catalogue"},
        {"name": "instances", "description": "DICOM file import, metadata and download"},
    ],
)
app.include_router(router)
registerExceptionHandlers(app)
