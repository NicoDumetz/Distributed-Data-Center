from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

from backend.db.sharding import DatabaseFragment

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None

TABLE_OPTIONS = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}
UID = mysql.VARCHAR(64, charset="ascii", collation="ascii_bin")
UNSIGNED_ID = mysql.BIGINT(unsigned=True)
DATETIME = mysql.DATETIME(fsp=6)


def isGlobalDatabase() -> bool:
    return op.get_bind().info.get("database_fragment") == DatabaseFragment.DBMS1.value


def upgrade() -> None:
    createClinicalTables()
    if isGlobalDatabase():
        createGlobalTables()


def createClinicalTables() -> None:
    op.create_table(
        "patients",
        sa.Column("id", UNSIGNED_ID, autoincrement=True, nullable=False),
        sa.Column("patient_code", sa.String(128, collation="utf8mb4_bin"), nullable=False),
        sa.Column("issuer_of_patient_id", sa.String(128, collation="utf8mb4_bin"), nullable=False),
        sa.Column("birth_date", sa.Date()),
        sa.Column("sex", sa.String(16)),
        sa.Column("created_at", DATETIME, server_default=sa.text("CURRENT_TIMESTAMP(6)"), nullable=False),
        sa.Column("updated_at", DATETIME, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("issuer_of_patient_id", "patient_code", name="uq_patients_issuer_code"),
        **TABLE_OPTIONS,
    )
    op.create_table(
        "studies",
        sa.Column("study_instance_uid", UID, nullable=False),
        sa.Column("patient_id", UNSIGNED_ID, nullable=False),
        sa.Column("study_id", sa.String(64)),
        sa.Column("accession_number", sa.String(64)),
        sa.Column("study_date", sa.Date()),
        sa.Column("study_time", mysql.TIME(fsp=6)),
        sa.Column("description", sa.String(255)),
        sa.Column("received_at", DATETIME, server_default=sa.text("CURRENT_TIMESTAMP(6)"), nullable=False),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], name="fk_studies_patient", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("study_instance_uid"),
        **TABLE_OPTIONS,
    )
    op.create_index("ix_studies_patient_date", "studies", ["patient_id", "study_date"])
    op.create_index("ix_studies_study_date", "studies", ["study_date"])
    op.create_table(
        "series",
        sa.Column("series_instance_uid", UID, nullable=False),
        sa.Column("study_instance_uid", UID, nullable=False),
        sa.Column("modality", sa.String(16), nullable=False),
        sa.Column("series_number", sa.Integer()),
        sa.Column("description", sa.String(255)),
        sa.Column("body_part_examined", sa.String(64)),
        sa.ForeignKeyConstraint(["study_instance_uid"], ["studies.study_instance_uid"], name="fk_series_study", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("series_instance_uid"),
        **TABLE_OPTIONS,
    )
    op.create_index("ix_series_study_uid", "series", ["study_instance_uid"])
    op.create_index("ix_series_modality", "series", ["modality"])
    op.create_table(
        "instances",
        sa.Column("sop_instance_uid", UID, nullable=False),
        sa.Column("series_instance_uid", UID, nullable=False),
        sa.Column("sop_class_uid", UID, nullable=False),
        sa.Column("instance_number", sa.Integer()),
        sa.Column("transfer_syntax_uid", UID),
        sa.Column("hdfs_path", mysql.VARCHAR(512, charset="utf8mb4", collation="utf8mb4_bin"), nullable=False),
        sa.Column("size_bytes", UNSIGNED_ID, nullable=False),
        sa.Column("sha256", mysql.CHAR(64, charset="ascii", collation="ascii_bin"), nullable=False),
        sa.Column("storage_state", mysql.ENUM("PENDING", "STORED", "FAILED"), server_default="PENDING", nullable=False),
        sa.Column("received_at", DATETIME, server_default=sa.text("CURRENT_TIMESTAMP(6)"), nullable=False),
        sa.ForeignKeyConstraint(["series_instance_uid"], ["series.series_instance_uid"], name="fk_instances_series", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("sop_instance_uid"),
        sa.UniqueConstraint("hdfs_path", name="uq_instances_hdfs_path"),
        **TABLE_OPTIONS,
    )
    op.create_index("ix_instances_series_uid", "instances", ["series_instance_uid"])


def createGlobalTables() -> None:
    op.create_table(
        "users",
        sa.Column("id", UNSIGNED_ID, autoincrement=True, nullable=False),
        sa.Column("username", sa.String(128), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", mysql.ENUM("ADMIN", "RADIOLOGIST"), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.Column("created_at", DATETIME, server_default=sa.text("CURRENT_TIMESTAMP(6)"), nullable=False),
        sa.Column("updated_at", DATETIME, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("username", name="uq_users_username"),
        **TABLE_OPTIONS,
    )
    op.create_table(
        "audit_logs",
        sa.Column("id", UNSIGNED_ID, autoincrement=True, nullable=False),
        sa.Column("user_id", UNSIGNED_ID),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("target_type", sa.String(64)),
        sa.Column("target_id", sa.String(128)),
        sa.Column("result", sa.String(16), nullable=False),
        sa.Column("details", sa.JSON()),
        sa.Column("event_at", DATETIME, server_default=sa.text("CURRENT_TIMESTAMP(6)"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_audit_logs_user", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        **TABLE_OPTIONS,
    )
    op.create_index("ix_audit_logs_user_id", "audit_logs", ["user_id"])
    op.create_index("ix_audit_logs_event_at", "audit_logs", ["event_at"])


def downgrade() -> None:
    if isGlobalDatabase():
        dropGlobalTables()
    dropClinicalTables()


def dropGlobalTables() -> None:
    op.drop_table("audit_logs")
    op.drop_table("users")


def dropClinicalTables() -> None:
    op.drop_table("instances")
    op.drop_table("series")
    op.drop_table("studies")
    op.drop_table("patients")
