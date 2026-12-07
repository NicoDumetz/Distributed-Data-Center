# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : test_upserts.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Monday December 07 2026
#
# ===========================================================================

from sqlalchemy import create_engine, select, text, update
from sqlalchemy.dialects import mysql
from sqlalchemy.dialects.mysql import insert
from sqlalchemy.dialects.sqlite import insert as sqliteInsert
from backend.db.course_models import Article, Read, User
from backend.db.upserts import physicalUpdateColumns, updateOnDuplicate


def testUpsertsCompilePythonAttributesToPhysicalSqlColumnNames():
    samples = (
        (User, {"id": "u1", "timestamp": "1506328859000", "uid": "u1", "name": "synthetic", "region": "Beijing", "prefer_tags": "science", "obtained_credits": 1}, ("prefer_tags", "obtained_credits"), ("preferTags", "obtainedCredits")),
        (Article, {"id": "a1", "timestamp": "1506328859000", "aid": "a1", "title": "synthetic", "category": "science", "article_tags": "science"}, ("article_tags",), ("articleTags",)),
        (Read, {"id": "r1", "timestamp": "1506328859000", "uid": "u1", "aid": "a1", "read_time_length": 20, "aggree_or_not": True, "comment_or_not": False, "share_or_not": False}, ("read_time_length", "aggree_or_not", "comment_or_not", "share_or_not"), ("readTimeLength", "aggreeOrNot", "commentOrNot", "shareOrNot")),
    )
    for model, values, attributes, columns in samples:
        statement = updateOnDuplicate(insert(model).values(values), model, attributes)
        compiled = str(statement.compile(dialect=mysql.dialect()))
        assert "INSERT INTO" in compiled and "ON DUPLICATE KEY UPDATE" in compiled
        for column in columns:
            assert f"`{column}` = VALUES(`{column}`)" in compiled


def testAliasedColumnsSupportInsertUpdateAndConflictUpsert():
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text('CREATE TABLE users (id VARCHAR(160) PRIMARY KEY, timestamp VARCHAR(14) NOT NULL, uid VARCHAR(128) NOT NULL UNIQUE, name VARCHAR(255) NOT NULL, region VARCHAR(16) NOT NULL, "preferTags" VARCHAR(255), "obtainedCredits" INTEGER)'))
    renamed = physicalUpdateColumns(User, ("prefer_tags", "obtained_credits"))
    with engine.begin() as connection:
        connection.execute(User.__table__.insert().values(id="u1", timestamp="1506328859000", uid="u1", name="first", region="Beijing", preferTags="science", obtainedCredits=1))
        connection.execute(update(User.__table__).where(User.__table__.c.id == "u1").values({"preferTags": "technology", "obtainedCredits": 2}))
        statement = sqliteInsert(User.__table__).values(id="u1", timestamp="1506328859000", uid="u1", name="upsert", region="Beijing", preferTags="history", obtainedCredits=3)
        connection.execute(statement.on_conflict_do_update(index_elements=["id"], set_={name: statement.excluded[name] for name in renamed}))
        row = connection.execute(select(User.__table__.c.preferTags, User.__table__.c.obtainedCredits).where(User.__table__.c.id == "u1")).one()
    assert row == ("history", 3)


def testCoreTableUpsertKeepsPhysicalKeys():
    values = {"aid": "a1", "id": "a1", "timestamp": "1506328859000", "title": "first", "category": "science", "articleTags": "science"}
    statement = updateOnDuplicate(insert(Article.__table__).values(values), Article.__table__, ("articleTags",))
    compiled = str(statement.compile(dialect=mysql.dialect()))
    assert "`articleTags` = VALUES(`articleTags`)" in compiled
