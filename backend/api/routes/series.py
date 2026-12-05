# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : series.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Saturday December 05 2026
#
# ===========================================================================

from fastapi import APIRouter, Depends, Query, Request, Response, status
from backend.api.audit_middleware import hashAuditTarget
from backend.api.dependencies import getCurrentUser, requireRoles
from backend.schemas.common import Page
from backend.schemas.series import SeriesCreateRequest, SeriesDetailResponse, SeriesUpdate
from backend.services.series import createSeries, deleteSeries, getSeries, listSeriesPage, updateSeries

router = APIRouter(tags=["series"], dependencies=[Depends(getCurrentUser)])


@router.post("/series", response_model=SeriesDetailResponse, status_code=status.HTTP_201_CREATED, summary="Create a series", responses={401: {"description": "Authentication required"}, 403: {"description": "Administrator role required"}, 404: {"description": "Examination not found"}, 409: {"description": "Series identifier already exists"}}, dependencies=[Depends(requireRoles("ADMIN"))])
def createSeriesRoute(payload: SeriesCreateRequest, request: Request) -> SeriesDetailResponse:
    result = createSeries(payload)
    request.state.audit_target_id = hashAuditTarget(result.series_instance_uid)
    return result


@router.get("/series", response_model=Page[SeriesDetailResponse], summary="List series globally", description="Returns a globally sorted page across both clinical fragments.", responses={401: {"description": "Authentication required"}})
def listSeriesRoute(study_instance_uid: str | None = Query(default=None, description="Filter by examination UID"), modality: str | None = Query(default=None, description="Filter by DICOM modality"), offset: int = Query(default=0, ge=0, le=10000), limit: int = Query(default=20, ge=1, le=100)) -> Page[SeriesDetailResponse]:
    return listSeriesPage(study_instance_uid, modality, offset, limit)


@router.get("/series/{series_instance_uid}", response_model=SeriesDetailResponse, summary="Get a series", responses={404: {"description": "Series not found"}})
def getSeriesRoute(series_instance_uid: str) -> SeriesDetailResponse:
    return getSeries(series_instance_uid)


@router.put("/series/{series_instance_uid}", response_model=SeriesDetailResponse, summary="Update series metadata", responses={401: {"description": "Authentication required"}, 403: {"description": "Administrator role required"}, 404: {"description": "Series not found"}}, dependencies=[Depends(requireRoles("ADMIN"))])
def updateSeriesRoute(series_instance_uid: str, payload: SeriesUpdate, request: Request) -> SeriesDetailResponse:
    result = updateSeries(series_instance_uid, payload)
    request.state.audit_target_id = hashAuditTarget(series_instance_uid)
    return result


@router.delete("/series/{series_instance_uid}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete an empty series", responses={401: {"description": "Authentication required"}, 403: {"description": "Administrator role required"}, 404: {"description": "Series not found"}, 409: {"description": "Series has linked instances"}}, dependencies=[Depends(requireRoles("ADMIN"))])
def deleteSeriesRoute(series_instance_uid: str) -> Response:
    deleteSeries(series_instance_uid)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
