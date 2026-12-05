# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : studies.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Saturday December 05 2026
#
# ===========================================================================

from datetime import date, datetime, time
from pydantic import BaseModel, ConfigDict, Field


class SeriesCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    series_instance_uid: str = Field(min_length=1, max_length=64, pattern=r"^[0-9]+(?:\.[0-9]+)*$", description="DICOM Series Instance UID", examples=["1.2.840.10008.1.2.1.1"])
    modality: str = Field(min_length=1, max_length=16, description="DICOM modality", examples=["CT"])
    series_number: int | None = Field(default=None, description="Optional series number", examples=[1])
    description: str | None = Field(default=None, max_length=255, description="Optional series description", examples=["Axial chest"])
    body_part_examined: str | None = Field(default=None, max_length=64, description="Optional examined body part", examples=["CHEST"])


class StudyCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    issuer_of_patient_id: str = Field(min_length=1, max_length=128, description="Issuer namespace for the patient code", examples=["DEMO-HOSPITAL"])
    patient_code: str = Field(min_length=1, max_length=128, description="Pseudonymized patient code", examples=["DEMO-0001"])
    study_instance_uid: str = Field(min_length=1, max_length=64, pattern=r"^[0-9]+(?:\.[0-9]+)*$", description="DICOM Study Instance UID", examples=["1.2.840.10008.1.2.1.100"])
    study_id: str | None = Field(default=None, max_length=64, description="Optional local study identifier", examples=["STUDY-001"])
    accession_number: str | None = Field(default=None, max_length=64, description="Optional accession number", examples=["ACC-001"])
    study_date: date | None = Field(default=None, description="Optional examination date", examples=["2025-03-08"])
    study_time: time | None = Field(default=None, description="Optional examination time", examples=["10:30:00"])
    description: str | None = Field(default=None, max_length=255, description="Optional examination description", examples=["Demo chest examination"])
    series: list[SeriesCreate] = Field(default_factory=list, description="Optional series created atomically with the examination")


class SeriesResponse(BaseModel):
    series_instance_uid: str
    modality: str
    series_number: int | None
    description: str | None
    body_part_examined: str | None


class InstanceResponse(BaseModel):
    sop_instance_uid: str
    series_instance_uid: str
    sop_class_uid: str
    instance_number: int | None
    transfer_syntax_uid: str | None
    hdfs_path: str
    size_bytes: int
    sha256: str
    storage_state: str
    received_at: datetime


class StudyResponse(BaseModel):
    study_instance_uid: str
    issuer_of_patient_id: str
    patient_code: str
    study_id: str | None
    accession_number: str | None
    study_date: date | None
    study_time: time | None
    description: str | None
    received_at: datetime


class StudyDetailResponse(StudyResponse):
    series: list[SeriesResponse]
    instances: list[InstanceResponse]


class StudyUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    study_id: str | None = Field(default=None, max_length=64)
    accession_number: str | None = Field(default=None, max_length=64)
    study_date: date | None = None
    study_time: time | None = None
    description: str | None = Field(default=None, max_length=255)
