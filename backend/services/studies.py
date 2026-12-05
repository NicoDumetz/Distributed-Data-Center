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
from sqlalchemy.exc import IntegrityError
from backend.core.errors import DuplicateResource, InvalidRequest, ResourceNotFound
from backend.db.connection import openClinicalSessions, openPatientSession
from backend.db.models import Instance, Patient, Series, Study
from backend.db.repositories.patients import getByIdentity
from backend.db.repositories.studies import deleteStudy as deleteStudyRow, getByUid, identifiersExist, insertStudy, listStudies, updateStudy as updateStudyRow
from backend.schemas.common import Page
from backend.schemas.studies import InstanceResponse, SeriesResponse, StudyCreate, StudyDetailResponse, StudyResponse, StudyUpdate
from backend.services.patients import normalizeIdentity
from backend.services.pagination import createPage, validatePage


def toStudyResponse(study: Study, patient: Patient) -> StudyResponse:
    return StudyResponse(study_instance_uid=study.study_instance_uid, issuer_of_patient_id=patient.issuer_of_patient_id, patient_code=patient.patient_code, study_id=study.study_id, accession_number=study.accession_number, study_date=study.study_date, study_time=study.study_time, description=study.description, received_at=study.received_at)


def createStudy(payload: StudyCreate) -> StudyResponse:
    issuer, code = normalizeIdentity(payload.issuer_of_patient_id, payload.patient_code)
    series_uids = [item.series_instance_uid for item in payload.series]
    if len(series_uids) != len(set(series_uids)):
        raise DuplicateResource("A series identifier is repeated in the request")
    with openClinicalSessions() as sessions:
        if any(identifiersExist(session, payload.study_instance_uid, series_uids) for session in sessions):
            raise DuplicateResource("A study or series identifier already exists")
    try:
        with openPatientSession(issuer, code) as session, session.begin():
            patient = getByIdentity(session, issuer, code)
            if patient is None:
                raise ResourceNotFound("Patient not found")
            study = insertStudy(session, patient, payload)
            return toStudyResponse(study, patient)
    except IntegrityError as error:
        raise DuplicateResource("A study or series identifier already exists") from error


def listStudyPage(issuer: str | None, code: str | None, date_from: date | None, date_to: date | None, modality: str | None, offset: int, limit: int) -> Page[StudyResponse]:
    validatePage(offset, limit)
    if (issuer is None) != (code is None):
        raise InvalidRequest("issuer_of_patient_id and patient_code must be provided together")
    if date_from is not None and date_to is not None and date_from > date_to:
        raise InvalidRequest("date_from must be on or before date_to")
    candidate_limit = offset + limit
    if issuer is not None and code is not None:
        issuer, code = normalizeIdentity(issuer, code)
        with openPatientSession(issuer, code) as session:
            rows, total = listStudies(session, issuer, code, date_from, date_to, modality, candidate_limit)
        items = [toStudyResponse(study, patient) for study, patient in rows]
        return createPage(items, total, offset, limit)
    with openClinicalSessions() as sessions:
        found = [listStudies(session, None, None, date_from, date_to, modality, candidate_limit) for session in sessions]
    rows = [(study, patient) for results, _ in found for study, patient in results]
    rows.sort(key=lambda row: row[0].study_instance_uid)
    rows.sort(key=lambda row: (row[0].study_date is not None, row[0].study_date or date.min), reverse=True)
    items = [toStudyResponse(study, patient) for study, patient in rows]
    return createPage(items, sum(total for _, total in found), offset, limit)


def toStudyDetail(result: tuple[Study, Patient, list[Series], list[Instance]]) -> StudyDetailResponse:
    study, patient, series, instances = result
    series_items = [SeriesResponse(series_instance_uid=item.series_instance_uid, modality=item.modality, series_number=item.series_number, description=item.description, body_part_examined=item.body_part_examined) for item in series]
    instance_items = [InstanceResponse(sop_instance_uid=item.sop_instance_uid, series_instance_uid=item.series_instance_uid, sop_class_uid=item.sop_class_uid, instance_number=item.instance_number, transfer_syntax_uid=item.transfer_syntax_uid, hdfs_path=item.hdfs_path, size_bytes=item.size_bytes, sha256=item.sha256, storage_state=item.storage_state, received_at=item.received_at) for item in instances]
    return StudyDetailResponse(**toStudyResponse(study, patient).model_dump(), series=series_items, instances=instance_items)


def getStudy(study_instance_uid: str) -> StudyDetailResponse:
    with openClinicalSessions() as sessions:
        for session in sessions:
            result = getByUid(session, study_instance_uid)
            if result is not None:
                return toStudyDetail(result)
    raise ResourceNotFound("Examination not found")


def updateStudy(study_uid: str, payload: StudyUpdate) -> StudyResponse:
    values = payload.model_dump(exclude_unset=True)
    if not values:
        raise InvalidRequest("At least one examination field must be provided")
    try:
        with openClinicalSessions() as sessions:
            for session in sessions:
                with session.begin():
                    study = session.get(Study, study_uid)
                    if study is not None:
                        patient = session.get(Patient, study.patient_id)
                        updateStudyRow(study, values)
                        session.flush()
                        return toStudyResponse(study, patient)
    except IntegrityError as error:
        raise InvalidRequest("Examination update violates a database constraint") from error
    raise ResourceNotFound("Examination not found")


def deleteStudy(study_uid: str) -> None:
    try:
        with openClinicalSessions() as sessions:
            for session in sessions:
                with session.begin():
                    study = session.get(Study, study_uid)
                    if study is not None:
                        deleteStudyRow(session, study)
                        session.flush()
                        return
    except IntegrityError as error:
        raise DuplicateResource("Examination cannot be deleted while series are linked to it") from error
    raise ResourceNotFound("Examination not found")
