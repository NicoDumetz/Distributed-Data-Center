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
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.db.models import Instance, Patient, Series, Study
from backend.schemas.studies import StudyCreate


def identifiersExist(session: Session, study_uid: str, series_uids: list[str]) -> bool:
    return session.get(Study, study_uid) is not None or any(session.get(Series, uid) is not None for uid in series_uids)


def insertStudy(session: Session, patient: Patient, payload: StudyCreate) -> Study:
    study = Study(patient_id=patient.id, study_instance_uid=payload.study_instance_uid, study_id=payload.study_id, accession_number=payload.accession_number, study_date=payload.study_date, study_time=payload.study_time, description=payload.description)
    session.add(study)
    session.flush()
    session.add_all([Series(study_instance_uid=study.study_instance_uid, **item.model_dump()) for item in payload.series])
    session.flush()
    session.refresh(study)
    return study


def listStudies(session: Session, issuer: str | None, code: str | None, date_from: date | None, date_to: date | None, modality: str | None, candidate_limit: int) -> tuple[list[tuple[Study, Patient]], int]:
    query = select(Study, Patient).join(Patient, Study.patient_id == Patient.id)
    count_query = select(func.count()).select_from(Study).join(Patient, Study.patient_id == Patient.id)
    if issuer is not None and code is not None:
        query = query.where(Patient.issuer_of_patient_id == issuer, Patient.patient_code == code)
        count_query = count_query.where(Patient.issuer_of_patient_id == issuer, Patient.patient_code == code)
    if date_from is not None:
        query = query.where(Study.study_date >= date_from)
        count_query = count_query.where(Study.study_date >= date_from)
    if date_to is not None:
        query = query.where(Study.study_date <= date_to)
        count_query = count_query.where(Study.study_date <= date_to)
    if modality is not None:
        matching = select(Series.study_instance_uid).where(Series.modality == modality)
        query = query.where(Study.study_instance_uid.in_(matching))
        count_query = count_query.where(Study.study_instance_uid.in_(matching))
    rows = list(session.execute(query.order_by(Study.study_date.desc(), Study.study_instance_uid).limit(candidate_limit)).all())
    return rows, session.scalar(count_query) or 0


def getByUid(session: Session, study_uid: str) -> tuple[Study, Patient, list[Series], list[Instance]] | None:
    study = session.get(Study, study_uid)
    if study is None:
        return None
    patient = session.get(Patient, study.patient_id)
    series = list(session.scalars(select(Series).where(Series.study_instance_uid == study_uid)).all())
    instances = list(session.scalars(select(Instance).where(Instance.series_instance_uid.in_([item.series_instance_uid for item in series]))).all()) if series else []
    return study, patient, series, instances


def updateStudy(study: Study, values: dict[str, object]) -> None:
    for name, value in values.items():
        setattr(study, name, value)


def deleteStudy(session: Session, study: Study) -> None:
    session.delete(study)
