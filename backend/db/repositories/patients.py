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
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from backend.db.models import Patient


def getByIdentity(session: Session, issuer: str, code: str) -> Patient | None:
    return session.scalar(select(Patient).where(Patient.issuer_of_patient_id == issuer, Patient.patient_code == code))


def insertPatient(session: Session, issuer: str, code: str, birth_date: date | None, sex: str | None) -> Patient:
    patient = Patient(issuer_of_patient_id=issuer, patient_code=code, birth_date=birth_date, sex=sex)
    session.add(patient)
    session.flush()
    session.refresh(patient)
    return patient


def listPatients(session: Session, issuer: str | None, code: str | None, birth_from: date | None, birth_to: date | None, candidate_limit: int) -> tuple[list[Patient], int]:
    query = select(Patient)
    count_query = select(func.count()).select_from(Patient)
    if issuer is not None:
        query = query.where(Patient.issuer_of_patient_id == issuer)
        count_query = count_query.where(Patient.issuer_of_patient_id == issuer)
    if code is not None:
        query = query.where(Patient.patient_code == code)
        count_query = count_query.where(Patient.patient_code == code)
    if birth_from is not None:
        query = query.where(Patient.birth_date >= birth_from)
        count_query = count_query.where(Patient.birth_date >= birth_from)
    if birth_to is not None:
        query = query.where(Patient.birth_date <= birth_to)
        count_query = count_query.where(Patient.birth_date <= birth_to)
    rows = list(session.scalars(query.order_by(Patient.issuer_of_patient_id, Patient.patient_code).limit(candidate_limit)).all())
    return rows, session.scalar(count_query) or 0


def updatePatient(patient: Patient, values: dict[str, object]) -> None:
    for name, value in values.items():
        setattr(patient, name, value)


def deletePatient(session: Session, patient: Patient) -> None:
    session.delete(patient)
