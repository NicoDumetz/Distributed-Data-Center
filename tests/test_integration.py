# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : test_integration.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

import hashlib
import io
import json
import os
import subprocess
import sys
import time
import uuid
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import pytest
from pydicom.dataset import FileDataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, SecondaryCaptureImageStorage, generate_uid
from sqlalchemy import select

from backend.db.connection import openGlobalSession
from backend.db.models import AuditLog
from backend.schemas.users import UserCreate
from backend.services.users import createUser

pytestmark = pytest.mark.integration


class ApiResponse:
    def __init__(self, status_code: int, content: bytes) -> None:
        self.status_code = status_code
        self.content = content

    def json(self):
        return json.loads(self.content) if self.content else None


class ApiClient:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url
        self.headers = {}

    def request(self, method: str, path: str, json_body=None, files=None):
        headers = dict(self.headers)
        if files:
            boundary = uuid.uuid4().hex
            filename, content, content_type = files["file"]
            body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\nContent-Type: {content_type}\r\n\r\n".encode() + content + f"\r\n--{boundary}--\r\n".encode())
            headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
        elif json_body is not None:
            body = json.dumps(json_body).encode()
            headers["Content-Type"] = "application/json"
        else:
            body = None
        request = Request(f"{self.base_url}{path}", data=body, headers=headers, method=method)
        try:
            with urlopen(request, timeout=20) as response:
                return ApiResponse(response.status, response.read())
        except HTTPError as error:
            return ApiResponse(error.code, error.read())

    def get(self, path: str):
        return self.request("GET", path)

    def post(self, path: str, json=None, files=None):
        return self.request("POST", path, json, files)

    def put(self, path: str, json=None):
        return self.request("PUT", path, json)

    def delete(self, path: str):
        return self.request("DELETE", path)


def makeDicom(patient_code: str, sop_uid: str | None = None) -> tuple[bytes, str]:
    sop_uid, study_uid, series_uid = sop_uid or generate_uid(), generate_uid(), generate_uid()
    meta = FileMetaDataset()
    meta.MediaStorageSOPClassUID = SecondaryCaptureImageStorage
    meta.MediaStorageSOPInstanceUID = sop_uid
    meta.TransferSyntaxUID = ExplicitVRLittleEndian
    stream = io.BytesIO()
    dataset = FileDataset(stream, {}, file_meta=meta, preamble=b"\0" * 128)
    dataset.PatientID = patient_code
    dataset.PatientName = "SYNTHETIC^PATIENT"
    dataset.IssuerOfPatientID = "TEST-HOSPITAL"
    dataset.StudyInstanceUID = study_uid
    dataset.SeriesInstanceUID = series_uid
    dataset.SOPInstanceUID = sop_uid
    dataset.SOPClassUID = SecondaryCaptureImageStorage
    dataset.Modality = "OT"
    dataset.is_little_endian = True
    dataset.is_implicit_VR = False
    dataset.save_as(stream, enforce_file_format=True)
    return stream.getvalue(), sop_uid


@pytest.fixture(scope="module")
def client():
    if os.getenv("RUN_INTEGRATION_TESTS") != "1":
        pytest.skip("Set RUN_INTEGRATION_TESTS=1 after starting MySQL, HDFS and applying migrations")
    suffix = uuid.uuid4().hex[:8]
    createUser(UserCreate(username=f"ci-admin-{suffix}", password="Synthetic-CI-password-42", role="ADMIN"))
    port = 8765
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", str(port)])
    test_client = ApiClient(f"http://127.0.0.1:{port}")
    try:
        for _ in range(60):
            try:
                if test_client.get("/health").status_code == 200:
                    break
            except (URLError, TimeoutError):
                time.sleep(1)
        else:
            pytest.fail("FastAPI server did not become ready")
        login = test_client.post("/auth/login", json={"username": f"ci-admin-{suffix}", "password": "Synthetic-CI-password-42"})
        assert login.status_code == 200
        test_client.headers["Authorization"] = f"Bearer {login.json()['access_token']}"
        yield test_client
    finally:
        server.terminate()
        server.wait(timeout=10)


def test_catalogCrudAndRolePermissions(client):
    patient_code = f"synthetic-{uuid.uuid4().hex[:10]}"
    patient = client.post("/patients", json={"patient_code": patient_code, "issuer_of_patient_id": "TEST-HOSPITAL"})
    assert patient.status_code == 201
    assert "id" not in patient.json()
    assert client.get(f"/patients/TEST-HOSPITAL/{patient_code}").status_code == 200
    assert client.post("/patients", json={"patient_code": patient_code, "issuer_of_patient_id": "TEST-HOSPITAL"}).status_code == 409
    missing = client.get("/patients/TEST-HOSPITAL/missing-synthetic")
    assert missing.status_code == 404
    assert client.put(f"/patients/TEST-HOSPITAL/{patient_code}", json={"sex": "O"}).status_code == 200
    study_uid = generate_uid()
    study = client.post("/studies", json={"study_instance_uid": study_uid, "issuer_of_patient_id": "TEST-HOSPITAL", "patient_code": patient_code})
    assert study.status_code == 201
    assert client.get(f"/studies/{study_uid}").status_code == 200
    assert client.delete(f"/studies/{study_uid}").status_code == 204
    assert client.delete(f"/patients/TEST-HOSPITAL/{patient_code}").status_code == 204

    radiologist_name = f"ci-reader-{uuid.uuid4().hex[:8]}"
    createUser(UserCreate(username=radiologist_name, password="Synthetic-CI-password-42", role="RADIOLOGIST"))
    token = client.post("/auth/login", json={"username": radiologist_name, "password": "Synthetic-CI-password-42"}).json()["access_token"]
    reader = ApiClient("http://127.0.0.1:8765")
    reader.headers["Authorization"] = f"Bearer {token}"
    assert reader.delete("/patients/TEST-HOSPITAL/missing-synthetic").status_code == 403


def test_failedLoginIsAuditedWithoutCredentials(client):
    response = client.post("/auth/login", json={"username": "no-such-synthetic-user", "password": "Synthetic-CI-password-42"})
    assert response.status_code == 401
    with openGlobalSession() as session:
        entry = session.scalar(select(AuditLog).where(AuditLog.action == "auth.login").order_by(AuditLog.id.desc()).limit(1))
    assert entry is not None
    assert entry.result == "FAILURE"
    assert entry.details["status_code"] == 401
    assert "password" not in entry.details and "token" not in entry.details


def test_dicomHdfsRoundtripHashAndDedup(client):
    payload, sop_uid = makeDicom(f"synthetic-{uuid.uuid4().hex[:10]}")
    first = client.post("/instances", files={"file": ("synthetic.dcm", payload, "application/dicom")})
    assert first.status_code == 201
    data = first.json()["instance"]
    assert data["sha256"] == hashlib.sha256(payload).hexdigest()
    downloaded = client.get(f"/instances/{sop_uid}/file")
    assert downloaded.status_code == 200
    assert downloaded.content == payload
    duplicate = client.post("/instances", files={"file": ("synthetic.dcm", payload, "application/dicom")})
    assert duplicate.status_code == 200
    assert duplicate.json()["already_existed"] is True
    other, _ = makeDicom(f"synthetic-{uuid.uuid4().hex[:10]}", sop_uid)
    conflict = client.post("/instances", files={"file": ("synthetic.dcm", other, "application/dicom")})
    assert conflict.status_code == 409
    assert client.delete(f"/instances/{sop_uid}").status_code == 204
