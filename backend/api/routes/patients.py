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

from datetime import date
from fastapi import APIRouter, Query, Response, status
from backend.schemas.common import Page
from backend.schemas.patients import PatientCreate, PatientResponse, PatientUpdate
from backend.services.patients import createPatient, deletePatient, getPatient, listPatientPage, updatePatient

router = APIRouter(tags=["patients"])


@router.post("/patients", response_model=PatientResponse, status_code=status.HTTP_201_CREATED, summary="Create a patient", responses={409: {"description": "Patient identity already exists"}})
def createPatientRoute(payload: PatientCreate) -> PatientResponse:
    return createPatient(payload)


@router.get("/patients", response_model=Page[PatientResponse], summary="List patients", description="Returns a globally sorted page across DBMS1 and DBMS2.")
def listPatientsRoute(issuer_of_patient_id: str | None = Query(default=None, description="Exact identity issuer"), patient_code: str | None = Query(default=None, description="Exact pseudonymized patient code"), birth_from: date | None = Query(default=None, description="Inclusive birth date lower bound"), birth_to: date | None = Query(default=None, description="Inclusive birth date upper bound"), offset: int = Query(default=0, ge=0, le=10000, description="Number of matching records to skip"), limit: int = Query(default=20, ge=1, le=100, description="Maximum records to return")) -> Page[PatientResponse]:
    return listPatientPage(issuer_of_patient_id, patient_code, birth_from, birth_to, offset, limit)


@router.get("/patients/{issuer_of_patient_id}/{patient_code}", response_model=PatientResponse, summary="Get a patient by identity", responses={404: {"description": "Patient not found"}})
def getPatientRoute(issuer_of_patient_id: str, patient_code: str) -> PatientResponse:
    return getPatient(issuer_of_patient_id, patient_code)


@router.put("/patients/{issuer_of_patient_id}/{patient_code}", response_model=PatientResponse, summary="Update patient demographics", responses={404: {"description": "Patient not found"}})
def updatePatientRoute(issuer_of_patient_id: str, patient_code: str, payload: PatientUpdate) -> PatientResponse:
    return updatePatient(issuer_of_patient_id, patient_code, payload)


@router.delete("/patients/{issuer_of_patient_id}/{patient_code}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a patient", responses={404: {"description": "Patient not found"}, 409: {"description": "Patient has linked examinations"}})
def deletePatientRoute(issuer_of_patient_id: str, patient_code: str) -> Response:
    deletePatient(issuer_of_patient_id, patient_code)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
