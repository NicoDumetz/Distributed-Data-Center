# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : instances.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Saturday December 05 2026
#
# ===========================================================================

from datetime import datetime
from pydantic import BaseModel
from backend.schemas.studies import InstanceResponse


class InstanceDetailResponse(InstanceResponse):
    issuer_of_patient_id: str
    patient_code: str
    study_instance_uid: str


class InstanceUploadResponse(BaseModel):
    already_existed: bool
    instance: InstanceDetailResponse


class InstanceListItem(BaseModel):
    sop_instance_uid: str
    series_instance_uid: str
    study_instance_uid: str
    issuer_of_patient_id: str
    patient_code: str
    size_bytes: int
    storage_state: str
    received_at: datetime
