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

from sqlalchemy import func, select
from sqlalchemy.orm import Session
from backend.db.models import Instance, Series, Study


def getByUid(session: Session, uid: str) -> Series | None:
    return session.get(Series, uid)


def listSeries(session: Session, study_uid: str | None, modality: str | None, candidate_limit: int) -> tuple[list[tuple[Series, str]], int]:
    query = select(Series, Series.study_instance_uid)
    count_query = select(func.count()).select_from(Series)
    if study_uid is not None:
        query = query.where(Series.study_instance_uid == study_uid)
        count_query = count_query.where(Series.study_instance_uid == study_uid)
    if modality is not None:
        query = query.where(Series.modality == modality)
        count_query = count_query.where(Series.modality == modality)
    rows = list(session.execute(query.order_by(Series.series_instance_uid).limit(candidate_limit)).all())
    return rows, session.scalar(count_query) or 0


def hasInstances(session: Session, uid: str) -> bool:
    return session.scalar(select(Instance.sop_instance_uid).where(Instance.series_instance_uid == uid).limit(1)) is not None


def updateSeries(series: Series, values: dict[str, object]) -> None:
    for name, value in values.items():
        setattr(series, name, value)


def deleteSeries(session: Session, series: Series) -> None:
    session.delete(series)
