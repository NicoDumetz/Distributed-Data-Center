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

from sqlalchemy.exc import IntegrityError
from backend.core.errors import DuplicateResource, InvalidRequest, ResourceNotFound
from backend.db.connection import openClinicalSessions
from backend.db.models import Series, Study
from backend.db.repositories.series import deleteSeries as deleteSeriesRow, getByUid, hasInstances, listSeries, updateSeries as updateSeriesRow
from backend.schemas.common import Page
from backend.schemas.series import SeriesCreateRequest, SeriesDetailResponse, SeriesUpdate
from backend.services.pagination import createPage, validatePage


def toSeriesResponse(series: Series) -> SeriesDetailResponse:
    return SeriesDetailResponse(series_instance_uid=series.series_instance_uid, study_instance_uid=series.study_instance_uid, modality=series.modality, series_number=series.series_number, description=series.description, body_part_examined=series.body_part_examined)


def createSeries(payload: SeriesCreateRequest) -> SeriesDetailResponse:
    try:
        with openClinicalSessions() as sessions:
            if any(getByUid(session, payload.series_instance_uid) is not None for session in sessions):
                raise DuplicateResource("Series identifier already exists")
            parent = next(((session, session.get(Study, payload.study_instance_uid)) for session in sessions if session.get(Study, payload.study_instance_uid) is not None), None)
            if parent is None:
                raise ResourceNotFound("Examination not found")
            session, study = parent
            session.commit()
            series = Series(series_instance_uid=payload.series_instance_uid, study_instance_uid=study.study_instance_uid, modality=payload.modality, series_number=payload.series_number, description=payload.description, body_part_examined=payload.body_part_examined)
            with session.begin():
                session.add(series)
                session.flush()
            return toSeriesResponse(series)
    except IntegrityError as error:
        raise DuplicateResource("Series identifier already exists") from error


def listSeriesPage(study_uid: str | None, modality: str | None, offset: int, limit: int) -> Page[SeriesDetailResponse]:
    validatePage(offset, limit)
    candidate_limit = offset + limit
    with openClinicalSessions() as sessions:
        found = [listSeries(session, study_uid, modality, candidate_limit) for session in sessions]
    rows = sorted((row for result, _ in found for row in result), key=lambda row: row[0].series_instance_uid)
    items = [toSeriesResponse(series) for series, _ in rows]
    return createPage(items, sum(total for _, total in found), offset, limit)


def getSeries(series_uid: str) -> SeriesDetailResponse:
    with openClinicalSessions() as sessions:
        for session in sessions:
            series = getByUid(session, series_uid)
            if series is not None:
                return toSeriesResponse(series)
    raise ResourceNotFound("Series not found")


def updateSeries(series_uid: str, payload: SeriesUpdate) -> SeriesDetailResponse:
    values = payload.model_dump(exclude_unset=True)
    if not values:
        raise InvalidRequest("At least one series field must be provided")
    try:
        with openClinicalSessions() as sessions:
            for session in sessions:
                with session.begin():
                    series = getByUid(session, series_uid)
                    if series is not None:
                        updateSeriesRow(series, values)
                        session.flush()
                        return toSeriesResponse(series)
    except IntegrityError as error:
        raise InvalidRequest("Series update violates a database constraint") from error
    raise ResourceNotFound("Series not found")


def deleteSeries(series_uid: str) -> None:
    try:
        with openClinicalSessions() as sessions:
            for session in sessions:
                with session.begin():
                    series = getByUid(session, series_uid)
                    if series is not None:
                        if hasInstances(session, series_uid):
                            raise DuplicateResource("Series cannot be deleted while instances are linked to it")
                        deleteSeriesRow(session, series)
                        session.flush()
                        return
    except IntegrityError as error:
        raise DuplicateResource("Series cannot be deleted while instances are linked to it") from error
    raise ResourceNotFound("Series not found")
