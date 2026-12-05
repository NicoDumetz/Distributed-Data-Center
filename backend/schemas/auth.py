# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : auth.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================


from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str = Field(min_length=1, max_length=128, examples=["pacs-admin"])
    password: str = Field(min_length=1, max_length=128, examples=["Enter-your-password"])


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
