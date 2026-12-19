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

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

COURSE_TIMESTAMP_PATTERN = r"^\d{13,14}$"


class CourseUserInput(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    id: str | None = Field(default=None, max_length=160, description="Source row ID; optional for API-created records")
    timestamp: str | None = Field(default=None, pattern=COURSE_TIMESTAMP_PATTERN, description="Generator timestamp in epoch milliseconds, represented as 13 or 14 digits")
    uid: str | None = Field(default=None, min_length=1, max_length=128, examples=["1"], description="Optional on create: the API assigns the next numeric uid when omitted")
    name: str = Field(min_length=1, max_length=255)
    gender: str | None = None
    email: str | None = None
    phone: str | None = None
    dept: str | None = None
    grade: str | None = None
    language: str | None = None
    region: Literal["Beijing", "HongKong"] = Field(examples=["Beijing"])
    role: str | None = None
    prefer_tags: str | None = Field(default=None, alias="preferTags")
    obtained_credits: int | None = Field(default=None, ge=0, alias="obtainedCredits")


class CourseUserResponse(CourseUserInput):
    id: str
    uid: str
    timestamp: str
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class ArticleCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True, from_attributes=True)

    id: str | None = Field(default=None, max_length=160, description="Source row ID; optional for API-created records")
    timestamp: str | None = Field(default=None, pattern=COURSE_TIMESTAMP_PATTERN)
    aid: str | None = Field(default=None, description="Omit to assign the next numeric article ID", min_length=1, max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$", examples=["1"])
    title: str = Field(min_length=1, max_length=512)
    category: Literal["science", "technology"]
    abstract: str | None = None
    article_tags: str | None = Field(default=None, alias="articleTags")
    authors: str | None = None
    language: str | None = None
    text: str | None = Field(default=None, description="Generator text filename stored under the article's HDFS directory")
    image: list[str] | None = Field(default=None, description="Image filenames from the generator's comma-separated field")
    video: str | None = None


class ArticleInput(ArticleCreate):
    aid: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$", examples=["1"])


class ArticleResponse(ArticleInput):
    id: str
    timestamp: str
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class ReadInput(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    id: str | None = Field(default=None, max_length=160, description="Source row ID; optional for API-created records")
    timestamp: str | None = Field(default=None, pattern=COURSE_TIMESTAMP_PATTERN)
    uid: str = Field(min_length=1, max_length=128)
    aid: str = Field(min_length=1, max_length=128)
    read_time_length: int | None = Field(default=None, ge=0, alias="readTimeLength")
    aggree_or_not: bool = Field(default=False, alias="aggreeOrNot")
    comment_or_not: bool = Field(default=False, alias="commentOrNot")
    comment_detail: str | None = Field(default=None, alias="commentDetail")
    share_or_not: bool = Field(default=False, alias="shareOrNot")


class ReadResponse(ReadInput):
    id: str
    timestamp: str
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class JoinedReadResponse(ReadResponse):
    user_name: str
    user_region: str
    article_title: str
    article_category: str


class BeReadResponse(BaseModel):
    id: str
    timestamp: str
    aid: str
    read_num: int = Field(alias="readNum")
    read_uid_list: list[str] = Field(alias="readUidList")
    comment_num: int = Field(alias="commentNum")
    comment_uid_list: list[str] = Field(alias="commentUidList")
    agree_num: int = Field(alias="agreeNum")
    agree_uid_list: list[str] = Field(alias="agreeUidList")
    share_num: int = Field(alias="shareNum")
    share_uid_list: list[str] = Field(alias="shareUidList")
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class PopularRankResponse(BaseModel):
    id: str
    timestamp: str
    temporal_granularity: str = Field(alias="temporalGranularity")
    article_aid_list: list[str] = Field(alias="articleAidList")
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)
