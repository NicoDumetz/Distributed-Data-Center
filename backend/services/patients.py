# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : patients.py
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
from backend.db.models import Patient
from backend.db.repositories.patients import deletePatient as deletePatientRow, getByIdentity, insertPatient, listPatients, updatePatient as updatePatientRow
from backend.db.sharding import normalizePatientIdentity
from backend.schemas.common import Page
from backend.schemas.patients import PatientCreate, PatientResponse, PatientUpdate
from backend.services.pagination import createPage, validatePage


def normalizeIdentity(issuer: str, code: str) -> tuple[str, str]:
    try:
        return normalizePatientIdentity(issuer, "issuer_of_patient_id"), normalizePatientIdentity(code, "patient_code")
    except ValueError as error:
        raise InvalidRequest(str(error)) from error


def toPatientResponse(patient: Patient) -> PatientResponse:
    return PatientResponse(patient_code=patient.patient_code, issuer_of_patient_id=patient.issuer_of_patient_id, birth_date=patient.birth_date, sex=patient.sex, created_at=patient.created_at, updated_at=patient.updated_at)


def createPatient(payload: PatientCreate) -> PatientResponse:
    issuer, code = normalizeIdentity(payload.issuer_of_patient_id, payload.patient_code)
    try:
        with openPatientSession(issuer, code) as session, session.begin():
            return toPatientResponse(insertPatient(session, issuer, code, payload.birth_date, payload.sex))
    except IntegrityError as error:
        raise DuplicateResource("A patient with this identity already exists") from error


def getPatient(issuer_of_patient_id: str, patient_code: str) -> PatientResponse:
    issuer, code = normalizeIdentity(issuer_of_patient_id, patient_code)
    with openPatientSession(issuer, code) as session:
        patient = getByIdentity(session, issuer, code)
        if patient is None:
            raise ResourceNotFound("Patient not found")
        return toPatientResponse(patient)


def listPatientPage(issuer: str | None, code: str | None, birth_from: date | None, birth_to: date | None, offset: int, limit: int) -> Page[PatientResponse]:
    validatePage(offset, limit)
    if (issuer is None) != (code is None):
        raise InvalidRequest("issuer_of_patient_id and patient_code must be provided together")
    if birth_from is not None and birth_to is not None and birth_from > birth_to:
        raise InvalidRequest("birth_from must be on or before birth_to")
    candidate_limit = offset + limit
    if issuer is not None and code is not None:
        issuer, code = normalizeIdentity(issuer, code)
        with openPatientSession(issuer, code) as session:
            rows, total = listPatients(session, issuer, code, birth_from, birth_to, candidate_limit)
        return createPage([toPatientResponse(row) for row in rows], total, offset, limit)
    with openClinicalSessions() as sessions:
        found = [listPatients(session, issuer, code, birth_from, birth_to, candidate_limit) for session in sessions]
    patients = sorted((patient for rows, _ in found for patient in rows), key=lambda patient: (patient.issuer_of_patient_id, patient.patient_code))
    return createPage([toPatientResponse(patient) for patient in patients], sum(total for _, total in found), offset, limit)


def updatePatient(issuer_of_patient_id: str, patient_code: str, payload: PatientUpdate) -> PatientResponse:
    issuer, code = normalizeIdentity(issuer_of_patient_id, patient_code)
    values = payload.model_dump(exclude_unset=True)
    if not values:
        raise InvalidRequest("At least one demographic field must be provided")
    with openPatientSession(issuer, code) as session, session.begin():
        patient = getByIdentity(session, issuer, code)
        if patient is None:
            raise ResourceNotFound("Patient not found")
        updatePatientRow(patient, values)
        session.flush()
        session.refresh(patient)
        return toPatientResponse(patient)


def deletePatient(issuer_of_patient_id: str, patient_code: str) -> None:
    issuer, code = normalizeIdentity(issuer_of_patient_id, patient_code)
    try:
        with openPatientSession(issuer, code) as session, session.begin():
            patient = getByIdentity(session, issuer, code)
            if patient is None:
                raise ResourceNotFound("Patient not found")
            deletePatientRow(session, patient)
            session.flush()
    except IntegrityError as error:
        raise DuplicateResource("Patient cannot be deleted while examinations are linked to it") from error
