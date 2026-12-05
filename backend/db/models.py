# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : models.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Saturday December 05 2026
#
# ===========================================================================

from datetime import date, datetime, time
from sqlalchemy import BigInteger, Boolean, Date, Enum, ForeignKey, Index, Integer, JSON, String, UniqueConstraint, func
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
DICOM_UID = mysql.VARCHAR(64, charset="ascii", collation="ascii_bin")


class Base(DeclarativeBase):
    pass


class Patient(Base):
    __tablename__ = "patients"
    __table_args__ = (
        UniqueConstraint("issuer_of_patient_id", "patient_code", name="uq_patients_issuer_code"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    id: Mapped[int] = mapped_column(BigInteger().with_variant(mysql.BIGINT(unsigned=True), "mysql"), primary_key=True, autoincrement=True)
    patient_code: Mapped[str] = mapped_column(String(128, collation="utf8mb4_bin"), nullable=False)
    issuer_of_patient_id: Mapped[str] = mapped_column(String(128, collation="utf8mb4_bin"), nullable=False)
    birth_date: Mapped[date | None] = mapped_column(Date)
    sex: Mapped[str | None] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=func.current_timestamp(6))
    updated_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=func.current_timestamp(6), onupdate=func.current_timestamp(6))


class Study(Base):
    __tablename__ = "studies"
    __table_args__ = (
        Index("ix_studies_patient_date", "patient_id", "study_date"),
        Index("ix_studies_study_date", "study_date"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    study_instance_uid: Mapped[str] = mapped_column(DICOM_UID, primary_key=True)
    patient_id: Mapped[int] = mapped_column(BigInteger().with_variant(mysql.BIGINT(unsigned=True), "mysql"), ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False)
    study_id: Mapped[str | None] = mapped_column(String(64))
    accession_number: Mapped[str | None] = mapped_column(String(64))
    study_date: Mapped[date | None] = mapped_column(Date)
    study_time: Mapped[time | None] = mapped_column(mysql.TIME(fsp=6))
    description: Mapped[str | None] = mapped_column(String(255))
    received_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=func.current_timestamp(6))


class Series(Base):
    __tablename__ = "series"
    __table_args__ = (
        Index("ix_series_study_uid", "study_instance_uid"),
        Index("ix_series_modality", "modality"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    series_instance_uid: Mapped[str] = mapped_column(DICOM_UID, primary_key=True)
    study_instance_uid: Mapped[str] = mapped_column(DICOM_UID, ForeignKey("studies.study_instance_uid", ondelete="RESTRICT"), nullable=False)
    modality: Mapped[str] = mapped_column(String(16), nullable=False)
    series_number: Mapped[int | None] = mapped_column(Integer)
    description: Mapped[str | None] = mapped_column(String(255))
    body_part_examined: Mapped[str | None] = mapped_column(String(64))


class Instance(Base):
    __tablename__ = "instances"
    __table_args__ = (
        UniqueConstraint("hdfs_path", name="uq_instances_hdfs_path"),
        Index("ix_instances_series_uid", "series_instance_uid"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    sop_instance_uid: Mapped[str] = mapped_column(DICOM_UID, primary_key=True)
    series_instance_uid: Mapped[str] = mapped_column(DICOM_UID, ForeignKey("series.series_instance_uid", ondelete="RESTRICT"), nullable=False)
    sop_class_uid: Mapped[str] = mapped_column(DICOM_UID, nullable=False)
    instance_number: Mapped[int | None] = mapped_column(Integer)
    transfer_syntax_uid: Mapped[str | None] = mapped_column(DICOM_UID)
    hdfs_path: Mapped[str] = mapped_column(mysql.VARCHAR(512, charset="utf8mb4", collation="utf8mb4_bin"), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger().with_variant(mysql.BIGINT(unsigned=True), "mysql"), nullable=False)
    sha256: Mapped[str] = mapped_column(mysql.CHAR(64, charset="ascii", collation="ascii_bin"), nullable=False)
    storage_state: Mapped[str] = mapped_column(Enum("PENDING", "STORED", "FAILED", name="instance_storage_state"), nullable=False, server_default="PENDING")
    received_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=func.current_timestamp(6))


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("username", name="uq_users_username"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    id: Mapped[int] = mapped_column(BigInteger().with_variant(mysql.BIGINT(unsigned=True), "mysql"), primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(128), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(Enum("ADMIN", "RADIOLOGIST", name="user_role"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="1")
    created_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=func.current_timestamp(6))
    updated_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=func.current_timestamp(6), onupdate=func.current_timestamp(6))


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_user_id", "user_id"),
        Index("ix_audit_logs_event_at", "event_at"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    id: Mapped[int] = mapped_column(BigInteger().with_variant(mysql.BIGINT(unsigned=True), "mysql"), primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(BigInteger().with_variant(mysql.BIGINT(unsigned=True), "mysql"), ForeignKey("users.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    target_type: Mapped[str | None] = mapped_column(String(64))
    target_id: Mapped[str | None] = mapped_column(String(128))
    result: Mapped[str] = mapped_column(String(16), nullable=False)
    details: Mapped[dict[str, object] | None] = mapped_column(JSON)
    event_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=func.current_timestamp(6))
