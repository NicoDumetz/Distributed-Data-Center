# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : derived.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Saturday December 19 2026
#
# ===========================================================================

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from backend.api.dependencies import getCurrentUser, requireRoles
from backend.core.errors import InvalidRequest, ResourceNotFound, ServiceUnavailable
from backend.db.connection import openSession
from backend.db.course_models import Article, BeRead
from backend.db.sharding import beReadFragments
from backend.schemas.common import BeReadPage
from backend.schemas.course import BeReadResponse
from backend.services import course_catalog

router = APIRouter(tags=["derived data"], dependencies=[Depends(getCurrentUser)])
adminAccess = Depends(requireRoles("ADMIN"))


@router.post("/admin/derived/be-read/rebuild", summary="Rebuild Be-Read from all Read fragments", dependencies=[adminAccess])
def rebuildBeReadRoute(request: Request) -> dict[str, int | str]:
    try:
        result = course_catalog.rebuildBeRead()
    except Exception as error:
        request.state.audit_details = {"result": "partial_or_failed", "operation": "be_read_rebuild"}
        raise ServiceUnavailable("Be-Read rebuild may be partial across DBMS; rerun to resume idempotently") from error
    request.state.audit_details = {"result": "success", "operation": "be_read_rebuild", **result}
    return {"state": "COMPLETED", **result}


@router.get("/be-read", response_model=BeReadPage[BeReadResponse], summary="List derived Be-Read aggregates")
def listBeReadRoute(offset: int = Query(0, ge=0, le=10000), limit: int = Query(20, ge=1, le=100), aid: str | None = None) -> BeReadPage[BeReadResponse]:
    rows = []
    fragment_aids = {}
    for category in (("science", "technology") if aid is None else (course_catalog.getArticle(aid).category,)):
        fragments = beReadFragments(category)
        for index, fragment in enumerate(fragments):
            with openSession(fragment) as session:
                query = select(BeRead).join(Article, Article.aid == BeRead.aid).where(Article.category == category)
                if aid:
                    query = query.where(BeRead.aid == aid)
                if index == 0:
                    rows.extend(session.scalars(query.order_by(BeRead.aid).limit(offset + limit)).all())
                aid_query = select(BeRead.aid).join(Article, Article.aid == BeRead.aid).where(Article.category == category)
                if aid:
                    aid_query = aid_query.where(BeRead.aid == aid)
                fragment_aids[(category, fragment)] = set(session.scalars(aid_query))
    unique = {row.aid: row for row in rows}
    items = [BeReadResponse.model_validate(row) for row in sorted(unique.values(), key=lambda row: row.aid)[offset:offset + limit]]
    if aid and not items:
        raise ResourceNotFound("Be-Read aggregate has not been computed")
    total, physical_total = course_catalog.beReadTotals(fragment_aids)
    return BeReadPage(items=items, total=total, physical_total=physical_total, offset=offset, limit=limit)


@router.post("/admin/derived/popular-rank/rebuild", summary="Recompute daily, weekly, and monthly top-five rankings", dependencies=[adminAccess])
def rebuildPopularRankRoute(request: Request) -> dict[str, object]:
    try:
        result = course_catalog.rebuildPopularRank()
    except Exception as error:
        request.state.audit_details = {"result": "partial_or_failed", "operation": "popular_rank_rebuild"}
        raise ServiceUnavailable("Popular-Rank rebuild may be partial; rerun to update all three placements") from error
    request.state.audit_details = {"result": "success", "operation": "popular_rank_rebuild"}
    return {"state": "COMPLETED", "rankings": result}


@router.get("/popular-rank/{granularity}", summary="Get a top-five rank with article details and HDFS references")
def getPopularRankRoute(granularity: str) -> dict[str, object]:
    try:
        rank = course_catalog.getPopularRank(granularity)
    except ValueError as error:
        raise InvalidRequest(str(error)) from error
    articles = [course_catalog.toArticleResponse(course_catalog.getArticle(aid)) for aid in rank.article_aid_list]
    return {"rank": rank, "articles": articles}
