"""Reserve article IDs once on DBMS1 before writing any replicas."""

import logging

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.core.errors import DuplicateResource, InvalidRequest, ServiceUnavailable
from backend.db.connection import openGlobalSession, openSession
from backend.db.course_models import Article
from backend.db.models import ArticleAidRegistry, ArticleAidSequence
from backend.db.sharding import DatabaseFragment

logger = logging.getLogger(__name__)


def numericAid(aid: str) -> int:
    return int(aid) if aid.isascii() and aid.isdecimal() else 0


def highestAid(session: Session) -> int:
    return max((numericAid(aid) for aid in session.scalars(select(Article.aid))), default=0)


def lockSequence(session: Session) -> ArticleAidSequence:
    sequence = session.get(ArticleAidSequence, 1, with_for_update=True)
    if sequence is None:
        raise ServiceUnavailable("Apply the article ID migration before creating articles")
    if sequence.last_numeric_aid is None:
        # Only the first writer after migration scans the pre-existing catalogue.
        with openSession(DatabaseFragment.DBMS2) as secondary:
            sequence.last_numeric_aid = str(max(highestAid(session), highestAid(secondary)))
    return sequence


def reserveArticleAid(aid: str | None, category: str) -> str:
    try:
        with openGlobalSession() as session, session.begin():
            sequence = lockSequence(session)
            last = int(sequence.last_numeric_aid)
            if aid is None:
                aid = str(last + 1)
                if len(aid) > 128:
                    raise ServiceUnavailable("Numeric article ID space exhausted")
            else:
                # A duplicate legacy ID must not become an API reservation and block import replay.
                with openSession(DatabaseFragment.DBMS2) as secondary:
                    if session.get(Article, aid) is not None or secondary.get(Article, aid) is not None:
                        raise DuplicateResource("aid already exists")
            sequence.last_numeric_aid = str(max(last, numericAid(aid)))
            session.add(ArticleAidRegistry(aid=aid, category=category))
            return aid
    except IntegrityError as error:
        raise DuplicateResource("aid already exists") from error


def registerImportedArticles(rows: list[dict[str, object]]) -> None:
    """Reserve a generator batch atomically, allowing retries of the same source rows."""
    incoming = {}
    for row in rows:
        aid = str(row["aid"])
        identity = (str(row["id"]), str(row["category"]))
        if incoming.setdefault(aid, identity) != identity:
            raise InvalidRequest("Conflicting article IDs in import")
    with openGlobalSession() as session, session.begin():
        sequence = lockSequence(session)
        reserved = session.scalars(select(ArticleAidRegistry).where(ArticleAidRegistry.aid.in_(incoming)))
        known = set()
        for item in reserved:
            if incoming.get(item.aid) != (item.import_id, item.category):
                raise InvalidRequest("Imported aid already belongs to another article")
            known.add(item.aid)
        # Existing installations may contain articles that predate the registry.
        missing = incoming.keys() - known
        if missing:
            query = select(Article.aid, Article.id, Article.category).where(Article.aid.in_(missing))
            with openSession(DatabaseFragment.DBMS2) as secondary:
                for db in (session, secondary):
                    for aid, source_id, category in db.execute(query):
                        if incoming.get(aid) != (source_id, category):
                            raise InvalidRequest("Imported aid conflicts with an existing article")
            for aid in missing:
                source_id, category = incoming[aid]
                session.add(ArticleAidRegistry(aid=aid, import_id=source_id, category=category))
        sequence.last_numeric_aid = str(max(int(sequence.last_numeric_aid), max(map(numericAid, incoming), default=0)))


def releaseUnusedArticleAid(aid: str) -> None:
    try:
        for fragment in DatabaseFragment:
            with openSession(fragment) as session:
                if session.get(Article, aid) is not None:
                    return
        with openGlobalSession() as session, session.begin():
            session.execute(delete(ArticleAidRegistry).where(ArticleAidRegistry.aid == aid))
    except Exception:
        logger.exception("Could not verify whether article reservation %s is unused", aid)
