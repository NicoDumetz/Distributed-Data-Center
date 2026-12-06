# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : course_models.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

from datetime import datetime
import time
from sqlalchemy import Index, Integer, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import Mapped, mapped_column
from backend.db.models import Base

COURSE_TIMESTAMP = mysql.CHAR(14, charset="ascii", collation="ascii_bin")


def currentCourseTimestamp() -> str:
    return str(int(time.time() * 1000))


class User(Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("uid", name="uq_course_users_uid"), Index("ix_course_users_region", "region"), {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"})

    id: Mapped[str] = mapped_column(String(160), primary_key=True)
    timestamp: Mapped[str] = mapped_column(COURSE_TIMESTAMP, nullable=False, default=currentCourseTimestamp, index=True)
    uid: Mapped[str] = mapped_column(String(128), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    gender: Mapped[str | None] = mapped_column(String(32))
    email: Mapped[str | None] = mapped_column(String(320))
    phone: Mapped[str | None] = mapped_column(String(64))
    dept: Mapped[str | None] = mapped_column(String(255))
    grade: Mapped[str | None] = mapped_column(String(128))
    language: Mapped[str | None] = mapped_column(String(64))
    region: Mapped[str] = mapped_column(String(16), nullable=False)
    role: Mapped[str | None] = mapped_column(String(128))
    prefer_tags: Mapped[str | None] = mapped_column("preferTags", String(255))
    obtained_credits: Mapped[int | None] = mapped_column("obtainedCredits", Integer)


class Article(Base):
    __tablename__ = "articles"
    __table_args__ = (Index("ix_articles_id", "id"), Index("ix_articles_category", "category"), Index("ix_articles_language", "language"), {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"})

    id: Mapped[str] = mapped_column(String(160), nullable=False)
    timestamp: Mapped[str] = mapped_column(COURSE_TIMESTAMP, nullable=False, default=currentCourseTimestamp, index=True)
    aid: Mapped[str] = mapped_column(String(128), primary_key=True)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    abstract: Mapped[str | None] = mapped_column(Text)
    article_tags: Mapped[str | None] = mapped_column("articleTags", String(255))
    authors: Mapped[str | None] = mapped_column(String(255))
    language: Mapped[str | None] = mapped_column(String(64))
    text: Mapped[str | None] = mapped_column(String(1024))
    image: Mapped[list[str] | None] = mapped_column(JSON)
    video: Mapped[str | None] = mapped_column(String(1024))


class Read(Base):
    __tablename__ = "reads"
    __table_args__ = (Index("ix_reads_uid_timestamp", "uid", "timestamp"), Index("ix_reads_aid_timestamp", "aid", "timestamp"), {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"})

    id: Mapped[str] = mapped_column(String(160), primary_key=True)
    timestamp: Mapped[str] = mapped_column(COURSE_TIMESTAMP, nullable=False, default=currentCourseTimestamp)
    uid: Mapped[str] = mapped_column(String(128), nullable=False)
    aid: Mapped[str] = mapped_column(String(128), nullable=False)
    read_time_length: Mapped[int | None] = mapped_column("readTimeLength", Integer)
    aggree_or_not: Mapped[bool] = mapped_column("aggreeOrNot", mysql.BOOLEAN(), nullable=False, default=False)
    comment_or_not: Mapped[bool] = mapped_column("commentOrNot", mysql.BOOLEAN(), nullable=False, default=False)
    comment_detail: Mapped[str | None] = mapped_column("commentDetail", Text)
    share_or_not: Mapped[bool] = mapped_column("shareOrNot", mysql.BOOLEAN(), nullable=False, default=False)


class BeRead(Base):
    __tablename__ = "be_read"
    __table_args__ = (UniqueConstraint("aid", name="uq_be_read_aid"), Index("ix_be_read_timestamp", "timestamp"), {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"})

    id: Mapped[str] = mapped_column(String(160), primary_key=True)
    timestamp: Mapped[str] = mapped_column(COURSE_TIMESTAMP, nullable=False, default=currentCourseTimestamp)
    aid: Mapped[str] = mapped_column(String(128), nullable=False)
    read_num: Mapped[int] = mapped_column("readNum", Integer, nullable=False, default=0)
    read_uid_list: Mapped[list[str]] = mapped_column("readUidList", JSON, nullable=False, default=list)
    comment_num: Mapped[int] = mapped_column("commentNum", Integer, nullable=False, default=0)
    comment_uid_list: Mapped[list[str]] = mapped_column("commentUidList", JSON, nullable=False, default=list)
    agree_num: Mapped[int] = mapped_column("agreeNum", Integer, nullable=False, default=0)
    agree_uid_list: Mapped[list[str]] = mapped_column("agreeUidList", JSON, nullable=False, default=list)
    share_num: Mapped[int] = mapped_column("shareNum", Integer, nullable=False, default=0)
    share_uid_list: Mapped[list[str]] = mapped_column("shareUidList", JSON, nullable=False, default=list)


class PopularRank(Base):
    __tablename__ = "popular_rank"
    __table_args__ = (UniqueConstraint("temporalGranularity", name="uq_popular_rank_granularity"), {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"})

    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    timestamp: Mapped[str] = mapped_column(COURSE_TIMESTAMP, nullable=False, default=currentCourseTimestamp)
    temporal_granularity: Mapped[str] = mapped_column("temporalGranularity", String(16), nullable=False)
    article_aid_list: Mapped[list[str]] = mapped_column("articleAidList", JSON, nullable=False, default=list)


class DatabaseRegistry(Base):
    __tablename__ = "database_registry"
    __table_args__ = ({"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},)

    dbms_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    hostname: Mapped[str] = mapped_column(String(255), nullable=False)
    port: Mapped[int] = mapped_column(Integer, nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    state: Mapped[str] = mapped_column(String(32), nullable=False)
    registered_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=func.current_timestamp(6))
    updated_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=func.current_timestamp(6), onupdate=func.current_timestamp(6))
