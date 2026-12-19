# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : 0001_initial_schema.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Saturday December 19 2026
#
# ===========================================================================

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql
from backend.db.sharding import DatabaseFragment

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None

TABLE_OPTIONS = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}
TIMESTAMP = mysql.CHAR(14, charset="ascii", collation="ascii_bin")


def isGlobalDbms() -> bool:
    return op.get_bind().info.get("database_fragment") == DatabaseFragment.DBMS1.value


def upgrade() -> None:
    createUsers()
    createArticles()
    createReads()
    createBeRead()
    createPopularRank()
    if isGlobalDbms():
        createAccountTables()
        createRegistry()
        createPersistentOperations()
        createUserUidRegistry()
        createBulkLoadOperations()
        createArticleAidRegistry()


def createUsers() -> None:
    op.create_table("users", sa.Column("id", sa.String(160), nullable=False), sa.Column("timestamp", TIMESTAMP, nullable=False), sa.Column("uid", sa.String(128), nullable=False), sa.Column("name", sa.String(255), nullable=False), sa.Column("gender", sa.String(32)), sa.Column("email", sa.String(320)), sa.Column("phone", sa.String(64)), sa.Column("dept", sa.String(255)), sa.Column("grade", sa.String(128)), sa.Column("language", sa.String(64)), sa.Column("region", sa.String(16), nullable=False), sa.Column("role", sa.String(128)), sa.Column("preferTags", sa.String(255)), sa.Column("obtainedCredits", sa.Integer()), sa.PrimaryKeyConstraint("id"), sa.UniqueConstraint("uid", name="uq_course_users_uid"), **TABLE_OPTIONS)
    op.create_index("ix_course_users_region", "users", ["region"])
    op.create_index("ix_users_timestamp", "users", ["timestamp"])


def createArticles() -> None:
    op.create_table("articles", sa.Column("id", sa.String(160), nullable=False), sa.Column("timestamp", TIMESTAMP, nullable=False), sa.Column("aid", sa.String(128), nullable=False), sa.Column("title", sa.String(512), nullable=False), sa.Column("category", sa.String(32), nullable=False), sa.Column("abstract", sa.Text()), sa.Column("articleTags", sa.String(255)), sa.Column("authors", sa.String(255)), sa.Column("language", sa.String(64)), sa.Column("text", sa.String(1024)), sa.Column("image", mysql.JSON()), sa.Column("video", sa.String(1024)), sa.PrimaryKeyConstraint("aid"), **TABLE_OPTIONS)
    op.create_index("ix_articles_id", "articles", ["id"])
    op.create_index("ix_articles_category", "articles", ["category"])
    op.create_index("ix_articles_language", "articles", ["language"])
    op.create_index("ix_articles_timestamp", "articles", ["timestamp"])


def createReads() -> None:
    op.create_table("reads", sa.Column("id", sa.String(160), nullable=False), sa.Column("timestamp", TIMESTAMP, nullable=False), sa.Column("uid", sa.String(128), nullable=False), sa.Column("aid", sa.String(128), nullable=False), sa.Column("readTimeLength", sa.Integer()), sa.Column("aggreeOrNot", sa.Boolean(), server_default=sa.text("0"), nullable=False), sa.Column("commentOrNot", sa.Boolean(), server_default=sa.text("0"), nullable=False), sa.Column("commentDetail", sa.Text()), sa.Column("shareOrNot", sa.Boolean(), server_default=sa.text("0"), nullable=False), sa.PrimaryKeyConstraint("id"), **TABLE_OPTIONS)
    op.create_index("ix_reads_uid_timestamp", "reads", ["uid", "timestamp"])
    op.create_index("ix_reads_aid_timestamp", "reads", ["aid", "timestamp"])


def createBeRead() -> None:
    op.create_table("be_read", sa.Column("id", sa.String(160), nullable=False), sa.Column("timestamp", TIMESTAMP, nullable=False), sa.Column("aid", sa.String(128), nullable=False), sa.Column("readNum", sa.Integer(), server_default=sa.text("0"), nullable=False), sa.Column("readUidList", mysql.JSON(), nullable=False), sa.Column("commentNum", sa.Integer(), server_default=sa.text("0"), nullable=False), sa.Column("commentUidList", mysql.JSON(), nullable=False), sa.Column("agreeNum", sa.Integer(), server_default=sa.text("0"), nullable=False), sa.Column("agreeUidList", mysql.JSON(), nullable=False), sa.Column("shareNum", sa.Integer(), server_default=sa.text("0"), nullable=False), sa.Column("shareUidList", mysql.JSON(), nullable=False), sa.PrimaryKeyConstraint("id"), sa.UniqueConstraint("aid", name="uq_be_read_aid"), **TABLE_OPTIONS)
    op.create_index("ix_be_read_timestamp", "be_read", ["timestamp"])


def createPopularRank() -> None:
    op.create_table("popular_rank", sa.Column("id", sa.String(16), nullable=False), sa.Column("timestamp", TIMESTAMP, nullable=False), sa.Column("temporalGranularity", sa.String(16), nullable=False), sa.Column("articleAidList", mysql.JSON(), nullable=False), sa.PrimaryKeyConstraint("id"), sa.UniqueConstraint("temporalGranularity", name="uq_popular_rank_granularity"), **TABLE_OPTIONS)


def createAccountTables() -> None:
    op.create_table("accounts", sa.Column("id", mysql.BIGINT(unsigned=True), autoincrement=True, nullable=False), sa.Column("username", sa.String(128), nullable=False), sa.Column("password_hash", sa.String(255), nullable=False), sa.Column("role", mysql.ENUM("ADMIN", "RADIOLOGIST"), nullable=False), sa.Column("is_active", sa.Boolean(), server_default=sa.text("1"), nullable=False), sa.Column("created_at", mysql.DATETIME(fsp=6), server_default=sa.text("CURRENT_TIMESTAMP(6)"), nullable=False), sa.Column("updated_at", mysql.DATETIME(fsp=6), server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"), nullable=False), sa.PrimaryKeyConstraint("id"), sa.UniqueConstraint("username", name="uq_accounts_username"), **TABLE_OPTIONS)
    op.create_table("audit_logs", sa.Column("id", mysql.BIGINT(unsigned=True), autoincrement=True, nullable=False), sa.Column("user_id", mysql.BIGINT(unsigned=True)), sa.Column("action", sa.String(64), nullable=False), sa.Column("target_type", sa.String(64)), sa.Column("target_id", sa.String(128)), sa.Column("result", sa.String(16), nullable=False), sa.Column("details", mysql.JSON()), sa.Column("event_at", mysql.DATETIME(fsp=6), server_default=sa.text("CURRENT_TIMESTAMP(6)"), nullable=False), sa.ForeignKeyConstraint(["user_id"], ["accounts.id"], name="fk_audit_logs_user", ondelete="SET NULL"), sa.PrimaryKeyConstraint("id"), **TABLE_OPTIONS)
    op.create_index("ix_audit_logs_user_id", "audit_logs", ["user_id"])
    op.create_index("ix_audit_logs_event_at", "audit_logs", ["event_at"])


def createRegistry() -> None:
    op.create_table("database_registry", sa.Column("dbms_id", sa.String(32), nullable=False), sa.Column("hostname", sa.String(255), nullable=False), sa.Column("port", sa.Integer(), nullable=False), sa.Column("role", sa.String(32), nullable=False), sa.Column("state", sa.String(32), nullable=False), sa.Column("registered_at", mysql.DATETIME(fsp=6), server_default=sa.text("CURRENT_TIMESTAMP(6)"), nullable=False), sa.Column("updated_at", mysql.DATETIME(fsp=6), server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"), nullable=False), sa.PrimaryKeyConstraint("dbms_id"), **TABLE_OPTIONS)


def createPersistentOperations() -> None:
    op.create_table("migration_operations", sa.Column("operation_id", sa.String(36), nullable=False), sa.Column("source_data_center", sa.String(64), nullable=False), sa.Column("destination_data_center", sa.String(64), nullable=False), sa.Column("status", sa.String(16), nullable=False), sa.Column("stage", sa.String(255), nullable=False), sa.Column("progress", mysql.JSON(), nullable=False), sa.Column("active_slot", sa.Integer()), sa.Column("lease_owner", sa.String(36)), sa.Column("lease_until", mysql.DATETIME(fsp=6)), sa.Column("started_at", mysql.DATETIME(fsp=6), server_default=sa.text("CURRENT_TIMESTAMP(6)"), nullable=False), sa.Column("updated_at", mysql.DATETIME(fsp=6), server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"), nullable=False), sa.Column("completed_at", mysql.DATETIME(fsp=6)), sa.Column("error_type", sa.String(128)), sa.Column("error_message", sa.String(512)), sa.PrimaryKeyConstraint("operation_id"), sa.UniqueConstraint("active_slot", name="uq_migration_operations_active_slot"), **TABLE_OPTIONS)
    op.create_index("ix_migration_operations_status", "migration_operations", ["status"])
    op.create_table("hdfs_content_checksums", sa.Column("hdfs_path", sa.String(768), nullable=False), sa.Column("source_sha256", sa.String(64), nullable=False), sa.Column("file_length", mysql.BIGINT(unsigned=True), nullable=False), sa.Column("hdfs_checksum_algorithm", sa.String(128), nullable=False), sa.Column("hdfs_checksum_bytes", sa.String(256), nullable=False), sa.Column("updated_at", mysql.DATETIME(fsp=6), server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"), nullable=False), sa.PrimaryKeyConstraint("hdfs_path"), **TABLE_OPTIONS)


def createUserUidRegistry() -> None:
    op.create_table("user_uid_registry", sa.Column("uid", sa.String(128), nullable=False), sa.Column("region", sa.String(16), nullable=False), sa.PrimaryKeyConstraint("uid"), **TABLE_OPTIONS)
    op.create_table("user_uid_sequence", sa.Column("id", mysql.TINYINT(unsigned=True), nullable=False), sa.Column("last_numeric_uid", mysql.BIGINT(unsigned=True), nullable=False), sa.PrimaryKeyConstraint("id"), **TABLE_OPTIONS)
    sequence_table = sa.table("user_uid_sequence", sa.column("id", mysql.TINYINT(unsigned=True)), sa.column("last_numeric_uid", mysql.BIGINT(unsigned=True)))
    op.bulk_insert(sequence_table, [{"id": 1, "last_numeric_uid": 0}])


def createBulkLoadOperations() -> None:
    op.create_table("bulk_load_operations", sa.Column("load_id", sa.String(64), nullable=False), sa.Column("source_manifest", sa.String(64), nullable=False), sa.Column("status", sa.String(16), nullable=False), sa.Column("checkpoint", mysql.JSON(), nullable=False), sa.Column("report", mysql.JSON()), sa.Column("error_type", sa.String(128)), sa.Column("started_at", mysql.DATETIME(fsp=6), server_default=sa.text("CURRENT_TIMESTAMP(6)"), nullable=False), sa.Column("updated_at", mysql.DATETIME(fsp=6), server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"), nullable=False), sa.PrimaryKeyConstraint("load_id"), **TABLE_OPTIONS)


def createArticleAidRegistry() -> None:
    sequence = op.create_table(
        "article_aid_sequence",
        sa.Column("id", mysql.TINYINT(unsigned=True), primary_key=True),
        sa.Column("last_numeric_aid", sa.String(128), nullable=True),
        **TABLE_OPTIONS,
    )
    # The first reservation reads both fragments, including existing technology articles.
    op.bulk_insert(sequence, [{"id": 1, "last_numeric_aid": None}])
    op.create_table(
        "article_aid_registry",
        sa.Column("aid", sa.String(128), primary_key=True),
        sa.Column("import_id", sa.String(160), nullable=True),
        sa.Column("category", sa.String(32), nullable=False),
        **TABLE_OPTIONS,
    )


def downgrade() -> None:
    if isGlobalDbms():
        op.drop_table("article_aid_registry")
        op.drop_table("article_aid_sequence")
        op.drop_table("bulk_load_operations")
        op.drop_table("user_uid_sequence")
        op.drop_table("user_uid_registry")
        op.drop_table("hdfs_content_checksums")
        op.drop_index("ix_migration_operations_status", table_name="migration_operations")
        op.drop_table("migration_operations")
        op.drop_table("database_registry")
        op.drop_table("audit_logs")
        op.drop_table("accounts")
    op.drop_table("popular_rank")
    op.drop_index("ix_be_read_timestamp", table_name="be_read")
    op.drop_table("be_read")
    op.drop_index("ix_reads_aid_timestamp", table_name="reads")
    op.drop_index("ix_reads_uid_timestamp", table_name="reads")
    op.drop_table("reads")
    op.drop_index("ix_articles_timestamp", table_name="articles")
    op.drop_index("ix_articles_language", table_name="articles")
    op.drop_index("ix_articles_category", table_name="articles")
    op.drop_index("ix_articles_id", table_name="articles")
    op.drop_table("articles")
    op.drop_index("ix_users_timestamp", table_name="users")
    op.drop_index("ix_course_users_region", table_name="users")
    op.drop_table("users")
