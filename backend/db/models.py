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
# Created     : Sunday December 06 2026
#
# ===========================================================================

from datetime import datetime
from sqlalchemy import BigInteger, Boolean, Enum, ForeignKey, Index, JSON, String, UniqueConstraint, func
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = (UniqueConstraint("username", name="uq_accounts_username"), {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"})

    id: Mapped[int] = mapped_column(BigInteger().with_variant(mysql.BIGINT(unsigned=True), "mysql"), primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(128), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(Enum("ADMIN", "RADIOLOGIST", name="user_role"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="1")
    created_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=func.current_timestamp(6))
    updated_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=func.current_timestamp(6), onupdate=func.current_timestamp(6))


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_logs_user_id", "user_id"), Index("ix_audit_logs_event_at", "event_at"), {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"})

    id: Mapped[int] = mapped_column(BigInteger().with_variant(mysql.BIGINT(unsigned=True), "mysql"), primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(BigInteger().with_variant(mysql.BIGINT(unsigned=True), "mysql"), ForeignKey("accounts.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    target_type: Mapped[str | None] = mapped_column(String(64))
    target_id: Mapped[str | None] = mapped_column(String(128))
    result: Mapped[str] = mapped_column(String(16), nullable=False)
    details: Mapped[dict[str, object] | None] = mapped_column(JSON)
    event_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=func.current_timestamp(6))


class UserUidRegistry(Base):
    __tablename__ = "user_uid_registry"
    __table_args__ = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}

    uid: Mapped[str] = mapped_column(String(128), primary_key=True)
    region: Mapped[str] = mapped_column(String(16), nullable=False)


class UserUidSequence(Base):
    __tablename__ = "user_uid_sequence"
    __table_args__ = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}

    id: Mapped[int] = mapped_column(mysql.TINYINT(unsigned=True), primary_key=True)
    last_numeric_uid: Mapped[int] = mapped_column(BigInteger().with_variant(mysql.BIGINT(unsigned=True), "mysql"), nullable=False)


class ArticleAidSequence(Base):
    __tablename__ = "article_aid_sequence"

    id: Mapped[int] = mapped_column(mysql.TINYINT(unsigned=True), primary_key=True)
    last_numeric_aid: Mapped[str | None] = mapped_column(String(128))


class ArticleAidRegistry(Base):
    __tablename__ = "article_aid_registry"

    aid: Mapped[str] = mapped_column(String(128), primary_key=True)
    import_id: Mapped[str | None] = mapped_column(String(160))
    category: Mapped[str] = mapped_column(String(32), nullable=False)


class MigrationOperation(Base):
    __tablename__ = "migration_operations"
    __table_args__ = (UniqueConstraint("active_slot", name="uq_migration_operations_active_slot"), {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"})

    operation_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    source_data_center: Mapped[str] = mapped_column(String(64), nullable=False)
    destination_data_center: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    stage: Mapped[str] = mapped_column(String(255), nullable=False)
    progress: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False, default=dict)
    active_slot: Mapped[int | None] = mapped_column()
    lease_owner: Mapped[str | None] = mapped_column(String(36))
    lease_until: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6))
    started_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=func.current_timestamp(6))
    updated_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=func.current_timestamp(6), onupdate=func.current_timestamp())
    completed_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6))
    error_type: Mapped[str | None] = mapped_column(String(128))
    error_message: Mapped[str | None] = mapped_column(String(512))


class HdfsContentChecksum(Base):
    __tablename__ = "hdfs_content_checksums"
    __table_args__ = ({"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},)

    hdfs_path: Mapped[str] = mapped_column(String(768), primary_key=True)
    source_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    file_length: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    hdfs_checksum_algorithm: Mapped[str] = mapped_column(String(128), nullable=False)
    hdfs_checksum_bytes: Mapped[str] = mapped_column(String(256), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=func.current_timestamp(6), onupdate=func.current_timestamp(6))


class BulkLoadOperation(Base):
    __tablename__ = "bulk_load_operations"
    __table_args__ = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}

    load_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    source_manifest: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    checkpoint: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False)
    report: Mapped[dict[str, object] | None] = mapped_column(JSON)
    error_type: Mapped[str | None] = mapped_column(String(128))
    started_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=func.current_timestamp(6))
    updated_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=func.current_timestamp(6), onupdate=func.current_timestamp(6))
