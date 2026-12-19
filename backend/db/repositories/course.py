# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : course.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

from sqlalchemy import BigInteger, cast, func, select
from sqlalchemy.orm import Session
from backend.db.course_models import Article, BeRead, PopularRank, Read, User


def findUser(session: Session, uid: str) -> User | None:
    return session.scalar(select(User).where(User.uid == uid))


def maxNumericUid(session: Session) -> int:
    numeric = User.uid.regexp_match("^[0-9]+$")
    return session.scalar(select(func.max(cast(User.uid, BigInteger))).where(numeric)) or 0


def listUsers(session: Session, region: str | None, name: str | None, offset: int, limit: int) -> tuple[list[User], int]:
    query = select(User)
    count_query = select(func.count()).select_from(User)
    if region:
        query, count_query = query.where(User.region == region), count_query.where(User.region == region)
    if name:
        query, count_query = query.where(User.name.like(f"%{name}%")), count_query.where(User.name.like(f"%{name}%"))
    return list(session.scalars(query.order_by(User.uid).offset(offset).limit(limit)).all()), session.scalar(count_query) or 0


def findArticle(session: Session, aid: str) -> Article | None:
    return session.scalar(select(Article).where(Article.aid == aid))


def listArticles(session: Session, category: str | None, title: str | None, language: str | None, offset: int, limit: int) -> tuple[list[Article], int]:
    query = select(Article)
    count_query = select(func.count()).select_from(Article)
    for field, value in ((Article.category, category), (Article.language, language)):
        if value:
            query, count_query = query.where(field == value), count_query.where(field == value)
    if title:
        query, count_query = query.where(Article.title.like(f"%{title}%")), count_query.where(Article.title.like(f"%{title}%"))
    return list(session.scalars(query.order_by(Article.aid).offset(offset).limit(limit)).all()), session.scalar(count_query) or 0


def insertRead(session: Session, values: dict[str, object]) -> Read:
    row = Read(**values)
    session.add(row)
    session.flush()
    session.refresh(row)
    return row


def findRead(session: Session, read_id: str, uid: str) -> Read | None:
    return session.scalar(select(Read).where(Read.id == read_id, Read.uid == uid))


def listReads(session: Session, uid: str | None, aid: str | None, offset: int, limit: int) -> tuple[list[Read], int]:
    query, count_query = select(Read), select(func.count()).select_from(Read)
    if uid:
        query, count_query = query.where(Read.uid == uid), count_query.where(Read.uid == uid)
    if aid:
        query, count_query = query.where(Read.aid == aid), count_query.where(Read.aid == aid)
    return list(session.scalars(query.order_by(Read.timestamp.desc(), Read.id).offset(offset).limit(limit)).all()), session.scalar(count_query) or 0


def findBeRead(session: Session, aid: str) -> BeRead | None:
    return session.scalar(select(BeRead).where(BeRead.aid == aid))


def findPopularRank(session: Session, granularity: str) -> PopularRank | None:
    return session.scalar(select(PopularRank).where(PopularRank.temporal_granularity == granularity))
