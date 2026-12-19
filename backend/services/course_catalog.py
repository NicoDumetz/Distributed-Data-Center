# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : course_catalog.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

from collections import defaultdict
from datetime import datetime, time, timezone
import logging
from uuid import uuid4
from sqlalchemy import func, select
from sqlalchemy.dialects.mysql import insert
from sqlalchemy.exc import IntegrityError
from backend.core.errors import DuplicateResource, InvalidRequest, ResourceNotFound, ServiceUnavailable
from backend.db.connection import openSession
from backend.db.course_models import Article, BeRead, PopularRank, Read, User, currentCourseTimestamp
from backend.db.repositories.course import findArticle, findRead, findUser, listArticles, maxNumericUid, listReads, listUsers
from backend.db.sharding import DatabaseFragment, articleFragments, beReadFragments, popularRankFragment, readFragment, selectUserFragment
from backend.db.upserts import updateOnDuplicate
from backend.schemas.common import Page
from backend.schemas.course import ArticleInput, ArticleResponse, CourseUserInput, CourseUserResponse, JoinedReadResponse, PopularRankResponse, ReadInput, ReadResponse
from backend.services.pagination import createPage, validatePage

logger = logging.getLogger(__name__)
ARTICLE_FIELDS = ("title", "abstract", "article_tags", "authors", "language", "text", "image", "video")


def toArticleResponse(row: Article) -> ArticleResponse:
    return ArticleResponse.model_validate(row)


def toUserResponse(row: User) -> CourseUserResponse:
    return CourseUserResponse.model_validate(row)


def toReadResponse(row: Read) -> ReadResponse:
    return ReadResponse.model_validate(row)


def getCourseUser(uid: str) -> CourseUserResponse:
    for fragment in DatabaseFragment:
        with openSession(fragment) as session:
            row = findUser(session, uid)
            if row is not None:
                return toUserResponse(row)
    raise ResourceNotFound("User not found")


UID_ALLOCATION_ATTEMPTS = 5


def createCourseUser(payload: CourseUserInput) -> CourseUserResponse:
    if payload.uid is not None:
        return insertCourseUser(payload, payload.uid)
    for _ in range(UID_ALLOCATION_ATTEMPTS):
        try:
            return insertCourseUser(payload, nextCourseUid())
        except DuplicateResource:
            continue
    raise ServiceUnavailable("Could not allocate a free uid; retry the request")


def nextCourseUid() -> str:
    highest = 0
    for fragment in DatabaseFragment:
        with openSession(fragment) as session:
            highest = max(highest, maxNumericUid(session))
    return str(highest + 1)


def insertCourseUser(payload: CourseUserInput, uid: str) -> CourseUserResponse:
    fragment = selectUserFragment(payload.region)
    for candidate in DatabaseFragment:
        with openSession(candidate) as session:
            if findUser(session, uid):
                raise DuplicateResource("uid already exists")
    try:
        with openSession(fragment) as session, session.begin():
            values = payload.model_dump(exclude={"id", "timestamp", "uid"})
            row = User(id=payload.id or f"user:{uid}", uid=uid, timestamp=payload.timestamp or currentCourseTimestamp(), **values)
            session.add(row)
            session.flush()
            session.refresh(row)
            return toUserResponse(row)
    except IntegrityError as error:
        raise DuplicateResource("uid already exists") from error


def updateCourseUser(uid: str, payload: CourseUserInput) -> CourseUserResponse:
    original = getCourseUser(uid)
    if (payload.uid is not None and payload.uid != uid) or payload.region != original.region:
        raise InvalidRequest("uid and region are immutable placement keys")
    fragment = selectUserFragment(original.region)
    with openSession(fragment) as session, session.begin():
        row = findUser(session, uid)
        if row is None:
            raise ResourceNotFound("User not found")
        for key, value in payload.model_dump(exclude={"id", "timestamp", "uid", "region"}).items():
            setattr(row, key, value)
        session.flush()
        session.refresh(row)
        return toUserResponse(row)


def listCourseUsers(offset: int, limit: int, region: str | None = None, name: str | None = None) -> Page[CourseUserResponse]:
    validatePage(offset, limit)
    if region:
        fragments = (selectUserFragment(region),)
    else:
        fragments = tuple(DatabaseFragment)
    rows, total = [], 0
    for fragment in fragments:
        with openSession(fragment) as session:
            found, count = listUsers(session, region, name, 0, offset + limit)
            rows.extend(found)
            total += count
    rows.sort(key=lambda row: row.uid)
    return createPage([toUserResponse(row) for row in rows], total, offset, limit)


def getArticle(aid: str) -> Article:
    for fragment in (DatabaseFragment.DBMS1, DatabaseFragment.DBMS2):
        with openSession(fragment) as session:
            row = findArticle(session, aid)
            if row is not None:
                return row
    raise ResourceNotFound("Article not found")


def articleValues(payload: ArticleInput) -> dict[str, object]:
    return payload.model_dump(exclude={"id", "timestamp"})


def writeArticle(payload: ArticleInput, update: bool = False) -> ArticleResponse:
    fragments = articleFragments(payload.category)
    values = articleValues(payload)
    if not update:
        try:
            getArticle(payload.aid)
        except ResourceNotFound:
            pass
        else:
            raise DuplicateResource("aid already exists")
    originals: dict[DatabaseFragment, dict[str, object] | None] = {}
    for fragment in fragments:
        with openSession(fragment) as session:
            current = findArticle(session, payload.aid)
            originals[fragment] = {key: getattr(current, key) for key in ("category", *ARTICLE_FIELDS)} if current else None
    if not update and any(originals.values()):
        raise DuplicateResource("aid already exists")
    if update and any(value is None for value in originals.values()):
        raise ServiceUnavailable("Article copies are inconsistent; repair placement before updating")
    updated: list[DatabaseFragment] = []
    try:
        for fragment in fragments:
            with openSession(fragment) as session, session.begin():
                current = findArticle(session, payload.aid)
                if update:
                    if current is None:
                        raise ResourceNotFound("Article not found")
                    if current.category != payload.category:
                        raise InvalidRequest("category is an immutable fragmentation key")
                    for key, value in values.items():
                        setattr(current, key, value)
                else:
                    session.add(Article(id=payload.id or f"article:{payload.aid}", timestamp=payload.timestamp or currentCourseTimestamp(), **values))
                session.flush()
            updated.append(fragment)
    except Exception as error:
        compensateArticle(payload.aid, updated, originals, update)
        if isinstance(error, (InvalidRequest, ResourceNotFound, DuplicateResource)):
            raise
        logger.exception("Distributed article write failed for aid %s", payload.aid)
        raise ServiceUnavailable("Article write was partial; retry after checking copy consistency") from error
    return toArticleResponse(getArticle(payload.aid))


def compensateArticle(aid: str, fragments: list[DatabaseFragment], originals: dict[DatabaseFragment, dict[str, object] | None], update: bool) -> None:
    for fragment in reversed(fragments):
        try:
            with openSession(fragment) as session, session.begin():
                row = findArticle(session, aid)
                previous = originals[fragment]
                if row is None:
                    continue
                if update and previous:
                    for key, value in previous.items():
                        setattr(row, key, value)
                else:
                    session.delete(row)
        except Exception:
            logger.exception("Article compensation failed for fragment %s", fragment.value)


def listCourseArticles(offset: int, limit: int, category: str | None = None, title: str | None = None, language: str | None = None) -> Page[ArticleResponse]:
    validatePage(offset, limit)
    categories = (category,) if category else ("science", "technology")
    rows, total = [], 0
    for item_category in categories:
        fragments = articleFragments(item_category)
        fragment = fragments[0]
        with openSession(fragment) as session:
            found, count = listArticles(session, item_category, title, language, 0, offset + limit)
        rows.extend(found)
        total += count
    rows.sort(key=lambda row: row.aid)
    return createPage([toArticleResponse(row) for row in rows], total, offset, limit)


def createRead(payload: ReadInput) -> ReadResponse:
    user = getCourseUser(payload.uid)
    getArticle(payload.aid)
    fragment = readFragment(user.region)
    values = payload.model_dump(exclude={"id", "timestamp"})
    with openSession(fragment) as session, session.begin():
        row = Read(id=payload.id or f"read:{uuid4().hex}", timestamp=payload.timestamp or currentCourseTimestamp(), **values)
        session.add(row)
        session.flush()
        session.refresh(row)
        return toReadResponse(row)


def updateRead(uid: str, read_id: str, payload: ReadInput) -> ReadResponse:
    if payload.uid != uid:
        raise InvalidRequest("Path uid and body uid must match")
    if payload.id is not None and payload.id != read_id:
        raise InvalidRequest("Path read ID and body ID must match")
    user = getCourseUser(uid)
    getArticle(payload.aid)
    with openSession(readFragment(user.region)) as session, session.begin():
        row = findRead(session, read_id, uid)
        if row is None:
            raise ResourceNotFound("Read record not found for this user")
        for key, value in payload.model_dump(exclude={"id", "timestamp"}).items():
            setattr(row, key, value)
        if payload.timestamp is not None:
            row.timestamp = payload.timestamp
        session.flush()
        session.refresh(row)
        return toReadResponse(row)


def listCourseReads(offset: int, limit: int, uid: str | None = None, aid: str | None = None) -> Page[ReadResponse]:
    validatePage(offset, limit)
    fragments = (readFragment(getCourseUser(uid).region),) if uid else tuple(DatabaseFragment)
    rows, total = [], 0
    for fragment in fragments:
        with openSession(fragment) as session:
            found, count = listReads(session, uid, aid, 0, offset + limit)
        rows.extend(found)
        total += count
    rows.sort(key=lambda row: (row.timestamp, row.id), reverse=True)
    return createPage([toReadResponse(row) for row in rows], total, offset, limit)


def listJoinedUserReads(uid: str, offset: int, limit: int) -> Page[JoinedReadResponse]:
    user = getCourseUser(uid)
    reads = listCourseReads(offset, limit, uid=uid)
    aids = {row.aid for row in reads.items}
    articles: dict[str, Article] = {}
    for fragment in DatabaseFragment:
        with openSession(fragment) as session:
            found = session.scalars(select(Article).where(Article.aid.in_(aids))).all() if aids else []
            articles.update({row.aid: row for row in found})
    return Page(items=[JoinedReadResponse(**row.model_dump(), user_name=user.name, user_region=user.region, article_title=articles[row.aid].title, article_category=articles[row.aid].category) for row in reads.items], total=reads.total, offset=offset, limit=limit)


def rebuildBeRead() -> dict[str, int]:
    aggregates: dict[str, dict[str, object]] = defaultdict(lambda: {"read_count": 0, "read": set(), "comment_count": 0, "comment": set(), "agree_count": 0, "agree": set(), "share_count": 0, "share": set()})
    for fragment in DatabaseFragment:
        with openSession(fragment) as session:
            query = select(Read.uid, Read.aid, Read.comment_or_not, Read.aggree_or_not, Read.share_or_not).execution_options(stream_results=True)
            for uid, aid, commented, agreed, shared in session.execute(query).yield_per(5000):
                aggregateReadRecord(aggregates, uid, aid, commented, agreed, shared)
    categories = loadArticleCategories(aggregates)
    written, copies = 0, 0
    by_fragment: dict[DatabaseFragment, list[dict[str, object]]] = defaultdict(list)
    for aid, aggregate in aggregates.items():
        category = categories.get(aid)
        if category is None:
            continue
        values = {"id": f"be-read:{aid}", "timestamp": currentCourseTimestamp(), "aid": aid, "read_num": aggregate["read_count"], "read_uid_list": sorted(aggregate["read"]), "comment_num": aggregate["comment_count"], "comment_uid_list": sorted(aggregate["comment"]), "agree_num": aggregate["agree_count"], "agree_uid_list": sorted(aggregate["agree"]), "share_num": aggregate["share_count"], "share_uid_list": sorted(aggregate["share"])}
        for fragment in beReadFragments(category):
            by_fragment[fragment].append(values)
            copies += int(category == "science")
        written += 1
    for fragment, rows in by_fragment.items():
        with openSession(fragment) as session, session.begin():
            for start in range(0, len(rows), 250):
                statement = insert(BeRead).values(rows[start:start + 250])
                statement = updateOnDuplicate(statement, BeRead, [key for key in rows[start] if key != "id"])
                session.execute(statement)
    return {"articles": written, "science_copies_written": copies}


def loadArticleCategories(aids: dict[str, object]) -> dict[str, str]:
    categories = {}
    for fragment in DatabaseFragment:
        with openSession(fragment) as session:
            rows = session.execute(select(Article.aid, Article.category).where(Article.aid.in_(list(aids)))).all() if aids else []
        categories.update({aid: category for aid, category in rows})
    return categories


def rebuildPopularRank() -> dict[str, list[str]]:
    latest = max((value for fragment in DatabaseFragment for value in [latestReadTimestamp(fragment)] if value), default=currentCourseTimestamp())
    latest_ms = int(latest)
    latest_date = datetime.fromtimestamp(latest_ms / 1000, tz=timezone.utc)
    daily_start = int(datetime.combine(latest_date.date(), time.min, tzinfo=timezone.utc).timestamp() * 1000)
    windows = {"daily": daily_start, "weekly": latest_ms - 7 * 86400000, "monthly": latest_ms - 30 * 86400000}
    results: dict[str, list[str]] = {}
    for granularity, start_ms in windows.items():
        start, end = str(start_ms), latest
        scores: dict[str, int] = defaultdict(int)
        for fragment in DatabaseFragment:
            with openSession(fragment) as session:
                rows = session.execute(select(Read.aid, func.count(), func.sum(Read.aggree_or_not), func.sum(Read.comment_or_not), func.sum(Read.share_or_not)).where(Read.timestamp >= start, Read.timestamp <= end).group_by(Read.aid)).all()
            for aid, reads, agrees, comments, shares in rows:
                scores[aid] += int(reads or 0) + int(agrees or 0) + int(comments or 0) + int(shares or 0)
        ranked = topPopularAids(scores)
        fragment = popularRankFragment(granularity)
        with openSession(fragment) as session, session.begin():
            statement = insert(PopularRank).values(id=granularity, timestamp=currentCourseTimestamp(), temporal_granularity=granularity, article_aid_list=ranked)
            session.execute(updateOnDuplicate(statement, PopularRank, ("article_aid_list", "timestamp")))
        results[granularity] = ranked
    return results


def latestReadTimestamp(fragment: DatabaseFragment) -> str | None:
    with openSession(fragment) as session:
        return session.scalar(select(func.max(Read.timestamp)))


def getPopularRank(granularity: str) -> PopularRankResponse:
    fragment = popularRankFragment(granularity)
    with openSession(fragment) as session:
        row = session.scalar(select(PopularRank).where(PopularRank.temporal_granularity == granularity))
        if row is None:
            raise ResourceNotFound("Popular rank has not been computed yet")
        return PopularRankResponse.model_validate(row)


def aggregateReadRecord(aggregates: dict[str, dict[str, object]], uid: str, aid: str, commented: bool, agreed: bool, shared: bool) -> None:
    values = aggregates.setdefault(aid, {"read_count": 0, "read": set(), "comment_count": 0, "comment": set(), "agree_count": 0, "agree": set(), "share_count": 0, "share": set()})
    values["read_count"] += 1
    values["read"].add(uid)
    if commented:
        values["comment_count"] += 1
        values["comment"].add(uid)
    if agreed:
        values["agree_count"] += 1
        values["agree"].add(uid)
    if shared:
        values["share_count"] += 1
        values["share"].add(uid)


def topPopularAids(scores: dict[str, int]) -> list[str]:
    return [aid for aid, _ in sorted(scores.items(), key=lambda item: (-item[1], item[0]))[:5]]


def beReadTotals(fragment_aids: dict[tuple[str, DatabaseFragment], set[str]]) -> tuple[int, int]:
    logical_aids: set[str] = set()
    physical = 0
    for aids in fragment_aids.values():
        logical_aids.update(aids)
        physical += len(aids)
    return len(logical_aids), physical
