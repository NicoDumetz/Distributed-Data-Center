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

import logging
import os
from pathlib import PurePosixPath
from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import Response
from sqlalchemy.exc import IntegrityError
from backend.api.dependencies import getCurrentUser, requireRoles
from backend.core.errors import DuplicateResource, InvalidRequest, ResourceNotFound, ServiceUnavailable
from backend.schemas.common import Page
from backend.schemas.course import ArticleCreate, ArticleInput, ArticleResponse, CourseUserInput, CourseUserResponse, JoinedReadResponse, ReadInput, ReadResponse
from backend.services import course_catalog
from backend.storage import storage

logger = logging.getLogger(__name__)
router = APIRouter(tags=["course catalog"], dependencies=[Depends(getCurrentUser)])
writeRoles = Depends(requireRoles("ADMIN", "RADIOLOGIST"))


@router.get("/catalog/users", response_model=Page[CourseUserResponse], summary="Search users across region fragments")
def listUsersRoute(offset: int = Query(0, ge=0, le=10000), limit: int = Query(20, ge=1, le=100), region: str | None = None, name: str | None = None) -> Page[CourseUserResponse]:
    try:
        return course_catalog.listCourseUsers(offset, limit, region, name)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/catalog/users/{uid}", response_model=CourseUserResponse, summary="Get one course User by uid")
def getUserRoute(uid: str) -> CourseUserResponse:
    return course_catalog.getCourseUser(uid)


@router.post("/catalog/users", response_model=CourseUserResponse, status_code=status.HTTP_201_CREATED, summary="Insert a course User in its region fragment")
def createUserRoute(payload: CourseUserInput, actor=writeRoles) -> CourseUserResponse:
    try:
        return course_catalog.createCourseUser(payload)
    except IntegrityError as error:
        raise DuplicateResource("uid already exists") from error


@router.put("/catalog/users/{uid}", response_model=CourseUserResponse, summary="Update a course User without changing its placement key")
def updateUserRoute(uid: str, payload: CourseUserInput, actor=writeRoles) -> CourseUserResponse:
    return course_catalog.updateCourseUser(uid, payload)


@router.get("/articles", response_model=Page[ArticleResponse], summary="Search articles in the prescribed category fragments")
def listArticlesRoute(offset: int = Query(0, ge=0, le=10000), limit: int = Query(20, ge=1, le=100), category: str | None = None, title: str | None = None, language: str | None = None) -> Page[ArticleResponse]:
    try:
        return course_catalog.listCourseArticles(offset, limit, category, title, language)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/articles/{aid}", response_model=ArticleResponse, summary="Get an article and its HDFS content references")
def getArticleRoute(aid: str) -> ArticleResponse:
    return course_catalog.toArticleResponse(course_catalog.getArticle(aid))


@router.post("/articles", response_model=ArticleResponse, status_code=status.HTTP_201_CREATED, summary="Insert an article; Science is replicated to both DBMS")
def createArticleRoute(payload: ArticleCreate, actor=writeRoles) -> ArticleResponse:
    try:
        return course_catalog.createArticle(payload)
    except IntegrityError as error:
        raise DuplicateResource("aid already exists") from error


@router.put("/articles/{aid}", response_model=ArticleResponse, summary="Update article metadata while preserving category placement")
def updateArticleRoute(aid: str, payload: ArticleInput, actor=writeRoles) -> ArticleResponse:
    if payload.aid != aid:
        raise InvalidRequest("Path aid and body aid must match")
    return course_catalog.writeArticle(payload, update=True)


@router.post("/articles/{aid}/contents/{content_type}", summary="Store one generated article resource in HDFS", description="Upload one text, image, or video file. Image uploads append references. Each upload is size limited, and file bytes are never logged.")
async def uploadArticleContentRoute(aid: str, content_type: str, request: Request, file: UploadFile = File(...), actor=writeRoles) -> dict[str, str]:
    article = course_catalog.getArticle(aid)
    raw_filename = file.filename or ""
    filename = PurePosixPath(raw_filename).name
    if content_type not in {"text", "image", "video"} or not filename or filename in {".", ".."} or filename != raw_filename or "/" in filename or "\\" in filename:
        raise InvalidRequest("Invalid article content type or filename")
    max_bytes = int(os.getenv("ARTICLE_CONTENT_MAX_BYTES", str(128 * 1024 * 1024)))
    content = await file.read(max_bytes + 1)
    if len(content) > max_bytes:
        raise HTTPException(status_code=413, detail="Article content exceeds ARTICLE_CONTENT_MAX_BYTES")
    article_dir = f"/articles/article{aid}"
    path = f"{article_dir}/{filename}"
    try:
        storage.mkdirs(article_dir)
        storage.put(path, content)
        updated = ArticleInput.model_validate(article).model_dump()
        if content_type == "image":
            updated["image"] = list(dict.fromkeys([*(updated.get("image") or []), filename]))
        else:
            updated[content_type] = filename
        course_catalog.writeArticle(ArticleInput.model_validate(updated), update=True)
    except Exception as error:
        try:
            storage.delete(path)
        except Exception:
            logger.exception("Could not clean up an unconfirmed article content write")
        if isinstance(error, (InvalidRequest, ResourceNotFound, ServiceUnavailable)):
            raise
        raise ServiceUnavailable("Article content write failed; the resource state is not confirmed") from error
    return {"aid": aid, "filename": filename, "content_type": content_type, "state": "STORED"}


@router.get("/articles/{aid}/contents/{filename:path}", summary="Download an article resource from HDFS")
def getArticleContentRoute(aid: str, filename: str) -> Response:
    article = course_catalog.getArticle(aid)
    refs = {"text": [article.text] if article.text else [], "image": article.image or [], "video": [article.video] if article.video else []}
    relative = PurePosixPath(filename)
    if relative.is_absolute() or any(part in {"", ".", ".."} for part in relative.parts) or "\\" in filename or filename not in {item for values in refs.values() for item in values}:
        raise ResourceNotFound("Article content not found")
    content = storage.read(f"/articles/article{aid}/{relative.as_posix()}")
    return Response(content=content, media_type="application/octet-stream", headers={"Content-Disposition": f'attachment; filename="{relative.name}"'})


@router.get("/reads", response_model=Page[ReadResponse], summary="Search Read records across user-region fragments")
def listReadsRoute(offset: int = Query(0, ge=0, le=10000), limit: int = Query(20, ge=1, le=100), uid: str | None = None, aid: str | None = None) -> Page[ReadResponse]:
    return course_catalog.listCourseReads(offset, limit, uid, aid)


@router.post("/reads", response_model=ReadResponse, status_code=status.HTTP_201_CREATED, summary="Insert Read into the fragment of its User")
def createReadRoute(payload: ReadInput, actor=writeRoles) -> ReadResponse:
    return course_catalog.createRead(payload)


@router.put("/catalog/users/{uid}/reads/{read_id}", response_model=ReadResponse, summary="Update a Read record in its User fragment")
def updateReadRoute(uid: str, read_id: str, payload: ReadInput, actor=writeRoles) -> ReadResponse:
    return course_catalog.updateRead(uid, read_id, payload)


@router.get("/catalog/users/{uid}/reads", response_model=Page[JoinedReadResponse], summary="Read history joined with User and Article details")
def userReadsRoute(uid: str, offset: int = Query(0, ge=0, le=10000), limit: int = Query(20, ge=1, le=100)) -> Page[JoinedReadResponse]:
    return course_catalog.listJoinedUserReads(uid, offset, limit)
