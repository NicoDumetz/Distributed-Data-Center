"""Create the course data-center schema on both MySQL fragments.

Revision ID: 0001_initial_schema
Revises:
"""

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


def downgrade() -> None:
    if isGlobalDbms():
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
