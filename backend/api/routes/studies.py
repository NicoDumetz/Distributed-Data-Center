# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : studies.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Saturday December 05 2026
#
# ===========================================================================

from datetime import date
from fastapi import APIRouter, Query, Response, status
from backend.schemas.common import Page
from backend.schemas.studies import StudyCreate, StudyDetailResponse, StudyResponse, StudyUpdate
from backend.services.studies import createStudy, deleteStudy, getStudy, listStudyPage, updateStudy

router = APIRouter(tags=["studies"])


@router.post("/studies", response_model=StudyResponse, status_code=status.HTTP_201_CREATED, summary="Create an examination", responses={404: {"description": "Patient not found"}, 409: {"description": "Study or series identifier already exists"}})
def createStudyRoute(payload: StudyCreate) -> StudyResponse:
    return createStudy(payload)


@router.get("/studies", response_model=Page[StudyResponse], summary="Search examinations", description="A complete patient identity queries its selected fragment. Without it, both fragments are queried and merged before pagination.")
def listStudiesRoute(issuer_of_patient_id: str | None = Query(default=None, description="Patient identity issuer"), patient_code: str | None = Query(default=None, description="Pseudonymized patient code"), date_from: date | None = Query(default=None, description="Inclusive examination date lower bound", examples=["2025-01-01"]), date_to: date | None = Query(default=None, description="Inclusive examination date upper bound", examples=["2025-12-31"]), modality: str | None = Query(default=None, description="Exact DICOM modality", examples=["CT"]), offset: int = Query(default=0, ge=0, le=10000), limit: int = Query(default=20, ge=1, le=100)) -> Page[StudyResponse]:
    return listStudyPage(issuer_of_patient_id, patient_code, date_from, date_to, modality, offset, limit)


@router.get("/studies/{study_instance_uid}", response_model=StudyDetailResponse, summary="Get examination, series and instance metadata", responses={404: {"description": "Examination not found"}})
def getStudyRoute(study_instance_uid: str) -> StudyDetailResponse:
    return getStudy(study_instance_uid)


@router.put("/studies/{study_instance_uid}", response_model=StudyResponse, summary="Update examination metadata", responses={404: {"description": "Examination not found"}})
def updateStudyRoute(study_instance_uid: str, payload: StudyUpdate) -> StudyResponse:
    return updateStudy(study_instance_uid, payload)


@router.delete("/studies/{study_instance_uid}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete an examination", responses={404: {"description": "Examination not found"}, 409: {"description": "Examination has linked series"}})
def deleteStudyRoute(study_instance_uid: str) -> Response:
    deleteStudy(study_instance_uid)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
