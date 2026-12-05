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
from fastapi import APIRouter, Depends, File, Query, Request, Response, UploadFile, status
from backend.api.audit_middleware import hashAuditTarget
from backend.api.dependencies import getCurrentUser, requireRoles
from backend.schemas.common import Page
from backend.schemas.studies import StudyCreate, StudyDetailResponse, StudyResponse, StudyUpdate
from backend.schemas.operations import StudyArchiveImportResponse
from backend.services.archive_import import importStudyArchive
from backend.core.config import loadSettings
from backend.core.errors import ArchiveImportConflict
from fastapi.responses import JSONResponse
from backend.services.studies import createStudy, deleteStudy, getStudy, listStudyPage, updateStudy

router = APIRouter(tags=["studies"], dependencies=[Depends(getCurrentUser)])


@router.post("/studies/import", response_model=StudyArchiveImportResponse, summary="Import a complete DICOM study ZIP", description="Accepts one ZIP for a single patient and Study Instance UID. Limits are configured by DICOM_ARCHIVE_MAX_FILES, DICOM_ARCHIVE_MAX_BYTES, DICOM_ARCHIVE_MAX_UNCOMPRESSED_BYTES and DICOM_MAX_INSTANCE_BYTES. Previously stored identical instances are skipped. HDFS and MySQL are not a distributed transaction: a storage failure can leave successful earlier instances imported and the failed instance marked FAILED.", responses={409: {"description": "An SOP Instance UID already exists with different content"}, 422: {"description": "Invalid ZIP or inconsistent DICOM metadata"}, 503: {"description": "Required storage service unavailable"}}, dependencies=[Depends(requireRoles("ADMIN", "RADIOLOGIST"))])
async def importStudyArchiveRoute(request: Request, file: UploadFile = File(description="ZIP archive containing DICOM Part 10 instances")) -> StudyArchiveImportResponse | JSONResponse:
    content = await file.read(loadSettings().max_archive_bytes + 1)
    request.state.audit_target_id = hashAuditTarget("grouped-study-import")
    try:
        result = importStudyArchive(content)
    except ArchiveImportConflict as error:
        request.state.audit_details = {"series_count": error.report.series_count, "instance_count": len(error.report.instances), "imported_count": 0, "duplicate_count": error.report.duplicate_count, "failed_count": error.report.failed_count}
        return JSONResponse(status_code=409, content={"detail": str(error), "result": error.report.model_dump(mode="json")})
    request.state.audit_target_id = hashAuditTarget(result.study_instance_uid)
    request.state.audit_details = {"series_count": result.series_count, "instance_count": len(result.instances), "imported_count": result.imported_count, "duplicate_count": result.duplicate_count, "failed_count": result.failed_count}
    return result


@router.post("/studies", response_model=StudyResponse, status_code=status.HTTP_201_CREATED, summary="Create an examination", responses={401: {"description": "Authentication required"}, 403: {"description": "Administrator role required"}, 404: {"description": "Patient not found"}, 409: {"description": "Study or series identifier already exists"}}, dependencies=[Depends(requireRoles("ADMIN"))])
def createStudyRoute(payload: StudyCreate, request: Request) -> StudyResponse:
    result = createStudy(payload)
    request.state.audit_target_id = hashAuditTarget(result.study_instance_uid)
    return result


@router.get("/studies", response_model=Page[StudyResponse], summary="Search examinations", description="A complete patient identity queries its selected fragment. Without it, both fragments are queried and merged before pagination.", responses={401: {"description": "Authentication required"}})
def listStudiesRoute(issuer_of_patient_id: str | None = Query(default=None, description="Patient identity issuer"), patient_code: str | None = Query(default=None, description="Pseudonymized patient code"), date_from: date | None = Query(default=None, description="Inclusive examination date lower bound", examples=["2025-01-01"]), date_to: date | None = Query(default=None, description="Inclusive examination date upper bound", examples=["2025-12-31"]), modality: str | None = Query(default=None, description="Exact DICOM modality", examples=["CT"]), offset: int = Query(default=0, ge=0, le=10000), limit: int = Query(default=20, ge=1, le=100)) -> Page[StudyResponse]:
    return listStudyPage(issuer_of_patient_id, patient_code, date_from, date_to, modality, offset, limit)


@router.get("/studies/{study_instance_uid}", response_model=StudyDetailResponse, summary="Get examination, series and instance metadata", responses={404: {"description": "Examination not found"}})
def getStudyRoute(study_instance_uid: str) -> StudyDetailResponse:
    return getStudy(study_instance_uid)


@router.put("/studies/{study_instance_uid}", response_model=StudyResponse, summary="Update examination metadata", responses={401: {"description": "Authentication required"}, 403: {"description": "Administrator role required"}, 404: {"description": "Examination not found"}}, dependencies=[Depends(requireRoles("ADMIN"))])
def updateStudyRoute(study_instance_uid: str, payload: StudyUpdate, request: Request) -> StudyResponse:
    result = updateStudy(study_instance_uid, payload)
    request.state.audit_target_id = hashAuditTarget(study_instance_uid)
    return result


@router.delete("/studies/{study_instance_uid}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete an examination", responses={401: {"description": "Authentication required"}, 403: {"description": "Administrator role required"}, 404: {"description": "Examination not found"}, 409: {"description": "Examination has linked series"}}, dependencies=[Depends(requireRoles("ADMIN"))])
def deleteStudyRoute(study_instance_uid: str) -> Response:
    deleteStudy(study_instance_uid)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
