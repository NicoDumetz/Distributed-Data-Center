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
from backend.db.sharding import DatabaseFragment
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


@lru_cache(maxsize=1)
def getExpansionEngine() -> Engine:
    password = os.getenv("DBMS3_ROOT_PASSWORD")
    host = os.getenv("DBMS3_HOST")
    if not password or not host:
        raise RuntimeError("DBMS3_HOST and DBMS3_ROOT_PASSWORD must configure the allowlisted expansion DBMS")
    url = URL.create("mysql+pymysql", username=os.getenv("DBMS3_USER", "root"), password=password, host=host, port=int(os.getenv("DBMS3_PORT", "3309")), database=os.getenv("MYSQL_DATABASE", "distributed_data_center"), query={"charset": "utf8mb4"})
    return create_engine(url, pool_pre_ping=True, pool_recycle=1800)


@lru_cache(maxsize=2)
def getDestinationEngine(fragment: DatabaseFragment) -> Engine:
    prefix = f"DC2_{fragment.name.upper()}"
    password = os.getenv(f"{prefix}_ROOT_PASSWORD")
    host = os.getenv(f"{prefix}_HOST")
    if not password or not host:
        raise RuntimeError(f"{prefix}_HOST and {prefix}_ROOT_PASSWORD must configure the destination data center")
    url = URL.create("mysql+pymysql", username=os.getenv(f"{prefix}_USER", "root"), password=password, host=host, port=int(os.getenv(f"{prefix}_PORT", "3310" if fragment is DatabaseFragment.DBMS1 else "3311")), database=os.getenv("MYSQL_DATABASE", "distributed_data_center"), query={"charset": "utf8mb4"})
    return create_engine(url, pool_pre_ping=True, pool_recycle=1800)


@contextmanager
def openSession(fragment: DatabaseFragment) -> Iterator[Session]:
    with getSessionMaker(fragment)() as session:
        yield session


@contextmanager
def openClinicalSessions() -> Iterator[tuple[Session, Session]]:
    with openSession(DatabaseFragment.DBMS1) as dbms1, openSession(DatabaseFragment.DBMS2) as dbms2:
        yield dbms1, dbms2


@contextmanager
def openGlobalSession() -> Iterator[Session]:
    with openSession(DatabaseFragment.DBMS1) as session:
        yield session
