# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : 0002_persistent_operations.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Monday December 07 2026
#
# ===========================================================================

"""Persist DC migration state and HDFS content checksums.

Revision ID: 0002_persistent_operations
Revises: 0001_initial_schema
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql
from backend.db.sharding import DatabaseFragment

revision = "0002_persistent_operations"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None
OPTIONS = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}


def isGlobalDbms() -> bool:
    return op.get_bind().info.get("database_fragment") == DatabaseFragment.DBMS1.value


def upgrade() -> None:
    if not isGlobalDbms():
        return
    op.create_table(
        "migration_operations",
        sa.Column("operation_id", sa.String(36), nullable=False),
        sa.Column("source_data_center", sa.String(64), nullable=False),
        sa.Column("destination_data_center", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("stage", sa.String(255), nullable=False),
        sa.Column("progress", mysql.JSON(), nullable=False),
        sa.Column("active_slot", sa.Integer()),
        sa.Column("lease_owner", sa.String(36)),
        sa.Column("lease_until", mysql.DATETIME(fsp=6)),
        sa.Column("started_at", mysql.DATETIME(fsp=6), server_default=sa.text("CURRENT_TIMESTAMP(6)"), nullable=False),
        sa.Column("updated_at", mysql.DATETIME(fsp=6), server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"), nullable=False),
        sa.Column("completed_at", mysql.DATETIME(fsp=6)),
        sa.Column("error_type", sa.String(128)),
        sa.Column("error_message", sa.String(512)),
        sa.PrimaryKeyConstraint("operation_id"),
        sa.UniqueConstraint("active_slot", name="uq_migration_operations_active_slot"),
        **OPTIONS,
    )
    op.create_index("ix_migration_operations_status", "migration_operations", ["status"])
    op.create_table(
        "hdfs_content_checksums",
        sa.Column("hdfs_path", sa.String(768), nullable=False),
        sa.Column("source_sha256", sa.String(64), nullable=False),
        sa.Column("file_length", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("hdfs_checksum_algorithm", sa.String(128), nullable=False),
        sa.Column("hdfs_checksum_bytes", sa.String(256), nullable=False),
        sa.Column("updated_at", mysql.DATETIME(fsp=6), server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"), nullable=False),
        sa.PrimaryKeyConstraint("hdfs_path"),
        **OPTIONS,
    )


def downgrade() -> None:
    if isGlobalDbms():
        op.drop_table("hdfs_content_checksums")
        op.drop_index("ix_migration_operations_status", table_name="migration_operations")
        op.drop_table("migration_operations")
