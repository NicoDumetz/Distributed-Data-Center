# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : sharding.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Saturday December 05 2026
#
# ===========================================================================

from enum import Enum
from hashlib import sha256
import unicodedata


class DatabaseFragment(str, Enum):
    DBMS1 = "dbms1"
    DBMS2 = "dbms2"


def normalizePatientIdentity(value: str, field_name: str) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{field_name} must be a string")

    normalized = unicodedata.normalize("NFC", value.strip())
    if not normalized or "\0" in normalized:
        raise ValueError(f"{field_name} must not be empty or contain a null character")
    return normalized


def selectPatientFragment(issuer_of_patient_id: str, patient_code: str) -> DatabaseFragment:
    issuer = normalizePatientIdentity(issuer_of_patient_id, "issuer_of_patient_id")
    code = normalizePatientIdentity(patient_code, "patient_code")
    identity = f"{issuer}\0{code}".encode("utf-8")
    fragment_number = sha256(identity).digest()[0] & 1
    return DatabaseFragment.DBMS1 if fragment_number == 0 else DatabaseFragment.DBMS2
