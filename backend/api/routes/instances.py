# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : instances.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Saturday December 05 2026
#
# ===========================================================================

from fastapi import APIRouter, Depends, File, Query, Request, Response, UploadFile, status
from fastapi.responses import Response as FileResponse
from backend.api.audit_middleware import hashAuditTarget
from backend.api.dependencies import getCurrentUser, requireRoles
from backend.schemas.common import Page
from backend.schemas.instances import InstanceDetailResponse, InstanceListItem, InstanceUploadResponse
from backend.schemas.operations import RetryInstanceResponse
from backend.services.instances import MAX_UPLOAD_BYTES, createInstance, deleteInstance, getInstance, getInstanceFile, listInstancePage, retryFailedInstance

router = APIRouter(tags=["instances"], dependencies=[Depends(getCurrentUser)])


@router.post("/instances", response_model=InstanceUploadResponse, status_code=status.HTTP_201_CREATED, summary="Import a DICOM file", description="Validates a DICOM Part 10 file up to 256 MiB, extracts metadata, stores it in HDFS and records it in the selected fragment. If IssuerOfPatientID is absent, DICOM_DEFAULT_ISSUER is used. Re-uploading the same SOP UID and file hash is idempotent. This endpoint has no PUT operation because DICOM metadata is extracted from the file.", responses={200: {"model": InstanceUploadResponse, "description": "The same SOP Instance UID and file hash were already stored"}, 409: {"description": "SOP Instance UID exists with different content"}, 422: {"description": "Invalid DICOM file or missing required attributes"}, 503: {"description": "HDFS is unavailable"}})
async def uploadInstanceRoute(request: Request, response: Response, file: UploadFile = File(description="DICOM Part 10 file")) -> InstanceUploadResponse:
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    result = createInstance(content)
    if result.already_existed and response is not None:
        response.status_code = status.HTTP_200_OK
    request.state.audit_target_id = hashAuditTarget(result.instance.sop_instance_uid)
    return result


@router.get("/instances", response_model=Page[InstanceListItem], summary="List instances globally", description="Lists instance metadata across both fragments; patient identity filters must be supplied together.")
def listInstancesRoute(study_instance_uid: str | None = Query(default=None), series_instance_uid: str | None = Query(default=None), issuer_of_patient_id: str | None = Query(default=None), patient_code: str | None = Query(default=None), offset: int = Query(default=0, ge=0, le=10000), limit: int = Query(default=20, ge=1, le=100)) -> Page[InstanceListItem]:
    return listInstancePage(study_instance_uid, series_instance_uid, issuer_of_patient_id, patient_code, offset, limit)


@router.post("/instances/{sop_instance_uid}/retry", response_model=RetryInstanceResponse, summary="Retry a failed DICOM storage operation", description="Upload the original DICOM again. Its SOP Instance UID and SHA-256 must match the existing PENDING or FAILED catalogue row.", dependencies=[Depends(requireRoles("ADMIN", "RADIOLOGIST"))], responses={404: {"description": "Instance not found"}, 409: {"description": "Uploaded content differs from the existing instance"}})
async def retryInstanceRoute(sop_instance_uid: str, request: Request, file: UploadFile = File(description="Original DICOM Part 10 file")) -> RetryInstanceResponse:
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    state = retryFailedInstance(content, sop_instance_uid)
    request.state.audit_target_id = hashAuditTarget(sop_instance_uid)
    request.state.audit_details = {"result": state}
    return RetryInstanceResponse(sop_instance_uid=sop_instance_uid, result="stored", storage_state=state)


@router.get("/instances/{sop_instance_uid}", response_model=InstanceDetailResponse, summary="Get DICOM instance metadata", responses={404: {"description": "Instance not found"}})
def getInstanceRoute(sop_instance_uid: str) -> InstanceDetailResponse:
    return getInstance(sop_instance_uid)


@router.get("/instances/{sop_instance_uid}/file", summary="Download a DICOM file", responses={200: {"content": {"application/dicom": {"schema": {"type": "string", "format": "binary"}}}}, 404: {"description": "Instance not found"}, 503: {"description": "The file is not available from HDFS"}})
def getInstanceFileRoute(sop_instance_uid: str) -> FileResponse:
    content, uid = getInstanceFile(sop_instance_uid)
    return FileResponse(content=content, media_type="application/dicom", headers={"Content-Disposition": f'attachment; filename="{uid}.dcm"'})


@router.delete("/instances/{sop_instance_uid}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete an instance and its HDFS file", responses={401: {"description": "Authentication required"}, 403: {"description": "Administrator role required"}, 404: {"description": "Instance not found"}, 503: {"description": "The deletion could not be completed"}}, dependencies=[Depends(requireRoles("ADMIN"))])
def deleteInstanceRoute(sop_instance_uid: str) -> Response:
    deleteInstance(sop_instance_uid)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
