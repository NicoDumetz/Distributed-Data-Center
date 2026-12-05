# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : patients.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Saturday December 05 2026
#
# ===========================================================================

from datetime import date, datetime
from pydantic import BaseModel, ConfigDict, Field


class PatientCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    patient_code: str = Field(min_length=1, max_length=128, description="Pseudonymized patient code", examples=["DEMO-0001"])
    issuer_of_patient_id: str = Field(min_length=1, max_length=128, description="Issuer namespace for the patient code", examples=["DEMO-HOSPITAL"])
    birth_date: date | None = Field(default=None, description="Optional date of birth", examples=["1980-04-12"])
    sex: str | None = Field(default=None, max_length=16, description="Optional demographic sex value", examples=["F"])


class PatientResponse(BaseModel):
    patient_code: str
    issuer_of_patient_id: str
    birth_date: date | None
    sex: str | None
    created_at: datetime
    updated_at: datetime


class PatientUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    birth_date: date | None = Field(default=None, description="Updated optional date of birth", examples=["1980-04-12"])
    sex: str | None = Field(default=None, max_length=16, description="Updated optional demographic sex value", examples=["F"])
