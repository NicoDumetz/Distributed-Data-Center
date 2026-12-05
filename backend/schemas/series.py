# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : series.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Saturday December 05 2026
#
# ===========================================================================

from pydantic import BaseModel, ConfigDict, Field
from backend.schemas.studies import SeriesCreate, SeriesResponse


class SeriesCreateRequest(SeriesCreate):
    study_instance_uid: str = Field(min_length=1, max_length=64, pattern=r"^[0-9]+(?:\.[0-9]+)*$", description="Parent DICOM Study Instance UID", examples=["1.2.840.10008.1.2.1.100"])


class SeriesUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    modality: str | None = Field(default=None, min_length=1, max_length=16)
    series_number: int | None = None
    description: str | None = Field(default=None, max_length=255)
    body_part_examined: str | None = Field(default=None, max_length=64)


class SeriesDetailResponse(SeriesResponse):
    study_instance_uid: str
