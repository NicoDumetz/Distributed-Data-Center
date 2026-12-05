# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : users.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


UserRole = Literal["ADMIN", "RADIOLOGIST"]


class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str = Field(min_length=3, max_length=128, examples=["radiologist-1"])
    password: str = Field(min_length=12, max_length=128, description="At least 12 characters; stored only as a salted PBKDF2 hash", examples=["Use-a-long-demo-passphrase"])
    role: UserRole = Field(examples=["RADIOLOGIST"])


class UserUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password: str | None = Field(default=None, min_length=12, max_length=128, description="Optional password replacement")
    role: UserRole | None = None
    is_active: bool | None = None


class UserResponse(BaseModel):
    username: str
    role: UserRole
    is_active: bool
    created_at: datetime
    updated_at: datetime
