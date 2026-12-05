# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : connection.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Saturday December 05 2026
#
# ===========================================================================

from contextlib import contextmanager
from functools import lru_cache
import os
from pathlib import Path
from typing import Iterator
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine, URL
from sqlalchemy.orm import Session, sessionmaker
from backend.db.sharding import DatabaseFragment, selectPatientFragment
load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def databaseUrl(fragment: DatabaseFragment) -> URL:
    prefix = fragment.name
    password = os.getenv(f"{prefix}_ROOT_PASSWORD")
    if password is None:
        raise RuntimeError(f"Missing {prefix}_ROOT_PASSWORD environment variable")

    return URL.create(
        "mysql+pymysql",
        username=os.getenv(f"{prefix}_USER", "root"),
        password=password,
        host=os.getenv(f"{prefix}_HOST", "127.0.0.1"),
        port=int(os.getenv(f"{prefix}_PORT", "3308" if fragment is DatabaseFragment.DBMS1 else "3307")),
        database=os.getenv("MYSQL_DATABASE", "distributed_data_center"),
        query={"charset": "utf8mb4"},
    )


@lru_cache(maxsize=2)
def getEngine(fragment: DatabaseFragment) -> Engine:
    return create_engine(databaseUrl(fragment), pool_pre_ping=True, pool_recycle=1800)


@lru_cache(maxsize=2)
def getSessionMaker(fragment: DatabaseFragment) -> sessionmaker[Session]:
    return sessionmaker(bind=getEngine(fragment), expire_on_commit=False)


@contextmanager
def openSession(fragment: DatabaseFragment) -> Iterator[Session]:
    with getSessionMaker(fragment)() as session:
        yield session


@contextmanager
def openPatientSession(issuer_of_patient_id: str, patient_code: str) -> Iterator[Session]:
    fragment = selectPatientFragment(issuer_of_patient_id, patient_code)
    with openSession(fragment) as session:
        yield session


@contextmanager
def openClinicalSessions() -> Iterator[tuple[Session, Session]]:
    with openSession(DatabaseFragment.DBMS1) as dbms1, openSession(DatabaseFragment.DBMS2) as dbms2:
        yield dbms1, dbms2


@contextmanager
def openGlobalSession() -> Iterator[Session]:
    with openSession(DatabaseFragment.DBMS1) as session:
        yield session
