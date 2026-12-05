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

from sqlalchemy import func, select
from sqlalchemy.orm import Session
from backend.db.models import Instance, Patient, Series, Study


def getWithIdentity(session: Session, uid: str) -> tuple[Instance, str, str, str] | None:
    row = session.execute(select(Instance, Series.study_instance_uid, Patient.issuer_of_patient_id, Patient.patient_code).join(Series, Instance.series_instance_uid == Series.series_instance_uid).join(Study, Series.study_instance_uid == Study.study_instance_uid).join(Patient, Study.patient_id == Patient.id).where(Instance.sop_instance_uid == uid)).first()
    return row


def listAllWithIdentity(session: Session) -> list[tuple[Instance, str, str, str]]:
    query = select(Instance, Series.study_instance_uid, Patient.issuer_of_patient_id, Patient.patient_code).join(Series, Instance.series_instance_uid == Series.series_instance_uid).join(Study, Series.study_instance_uid == Study.study_instance_uid).join(Patient, Study.patient_id == Patient.id)
    return list(session.execute(query).all())


def listInstances(session: Session, study_uid: str | None, series_uid: str | None, issuer: str | None, code: str | None, candidate_limit: int) -> tuple[list[tuple], int]:
    query = select(Instance, Series.study_instance_uid, Patient.issuer_of_patient_id, Patient.patient_code).join(Series, Instance.series_instance_uid == Series.series_instance_uid).join(Study, Series.study_instance_uid == Study.study_instance_uid).join(Patient, Study.patient_id == Patient.id)
    count_query = select(func.count()).select_from(Instance).join(Series, Instance.series_instance_uid == Series.series_instance_uid).join(Study, Series.study_instance_uid == Study.study_instance_uid).join(Patient, Study.patient_id == Patient.id)
    if study_uid is not None:
        query = query.where(Series.study_instance_uid == study_uid)
        count_query = count_query.where(Series.study_instance_uid == study_uid)
    if series_uid is not None:
        query = query.where(Instance.series_instance_uid == series_uid)
        count_query = count_query.where(Instance.series_instance_uid == series_uid)
    if issuer is not None and code is not None:
        query = query.where(Patient.issuer_of_patient_id == issuer, Patient.patient_code == code)
        count_query = count_query.where(Patient.issuer_of_patient_id == issuer, Patient.patient_code == code)
    rows = list(session.execute(query.order_by(Instance.sop_instance_uid).limit(candidate_limit)).all())
    return rows, session.scalar(count_query) or 0


def insertInstance(session: Session, **values: object) -> Instance:
    instance = Instance(**values)
    session.add(instance)
    session.flush()
    session.refresh(instance)
    return instance


def deleteInstance(session: Session, instance: Instance) -> None:
    session.delete(instance)


def updateStorageState(session: Session, instance: Instance, state: str) -> None:
    instance.storage_state = state
    session.flush()
