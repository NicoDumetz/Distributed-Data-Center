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
import zipfile
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import pytest
from pydicom import dcmread
from pydicom.dataset import FileDataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, SecondaryCaptureImageStorage, generate_uid
from sqlalchemy import select

from backend.db.connection import openGlobalSession, openPatientSession
from backend.db.models import AuditLog, Instance
from backend.db.repositories.instances import updateStorageState
from backend.schemas.users import UserCreate
from backend.services.users import createUser
from backend.storage import storage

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


def makeDicom(patient_code: str, sop_uid: str | None = None, study_uid: str | None = None, series_uid: str | None = None) -> tuple[bytes, str]:
    sop_uid, study_uid, series_uid = sop_uid or generate_uid(), study_uid or generate_uid(), series_uid or generate_uid()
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
    assert reader.get("/admin/cluster/datanodes").status_code == 403
    assert reader.post("/admin/cluster/datanodes").status_code == 403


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
    patient_code = f"synthetic-{uuid.uuid4().hex[:10]}"
    payload, sop_uid = makeDicom(patient_code)
    dicom = dcmread(io.BytesIO(payload), stop_before_pixels=True)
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
    assert client.delete(f"/series/{dicom.SeriesInstanceUID}").status_code == 204
    assert client.delete(f"/studies/{dicom.StudyInstanceUID}").status_code == 204
    assert client.delete(f"/patients/TEST-HOSPITAL/{patient_code}").status_code == 204


def test_groupedStudyImportRetryAndAudit(client):
    patient_code, study_uid = f"synthetic-zip-{uuid.uuid4().hex[:8]}", generate_uid()
    series_a, series_b = generate_uid(), generate_uid()
    first, first_uid = makeDicom(patient_code, study_uid=study_uid, series_uid=series_a)
    second, second_uid = makeDicom(patient_code, study_uid=study_uid, series_uid=series_b)
    archive_bytes = io.BytesIO()
    with zipfile.ZipFile(archive_bytes, "w") as archive:
        archive.writestr("series-a/one.dcm", first)
        archive.writestr("series-b/two.dcm", second)
        archive.writestr("__MACOSX/.DS_Store", b"ignored")
    uploaded = ("study.zip", archive_bytes.getvalue(), "application/zip")
    result = client.post("/studies/import", files={"file": uploaded})
    assert result.status_code == 200
    assert result.json()["imported_count"] == 2
    assert result.json()["series_count"] == 2
    assert {entry["sop_instance_uid"] for entry in result.json()["instances"]} == {first_uid, second_uid}
    duplicate = client.post("/studies/import", files={"file": uploaded})
    assert duplicate.status_code == 200 and duplicate.json()["duplicate_count"] == 2
    changed = dcmread(io.BytesIO(first))
    changed.PatientName = "SYNTHETIC^CHANGED"
    changed_stream = io.BytesIO()
    changed.save_as(changed_stream, enforce_file_format=True)
    conflict_archive = io.BytesIO()
    with zipfile.ZipFile(conflict_archive, "w") as archive:
        archive.writestr("changed.dcm", changed_stream.getvalue())
        archive.writestr("same.dcm", second)
    conflict = client.post("/studies/import", files={"file": ("conflict.zip", conflict_archive.getvalue(), "application/zip")})
    assert conflict.status_code == 409
    assert conflict.json()["result"]["failed_count"] == 1
    assert conflict.json()["result"]["duplicate_count"] == 1
    with openPatientSession("TEST-HOSPITAL", patient_code) as session, session.begin():
        row = session.get(Instance, first_uid)
        updateStorageState(session, row, "FAILED")
    retry = client.post(f"/instances/{first_uid}/retry", files={"file": ("retry.dcm", first, "application/dicom")})
    assert retry.status_code == 200 and retry.json()["storage_state"] == "STORED"
    with openGlobalSession() as session:
        audit = session.scalar(select(AuditLog).where(AuditLog.action == "study.import").order_by(AuditLog.id.desc()).limit(1))
    assert audit is not None and audit.details["imported_count"] == 0 and audit.details["duplicate_count"] == 1 and audit.details["failed_count"] == 1
    for sop_uid in (first_uid, second_uid):
        assert client.delete(f"/instances/{sop_uid}").status_code == 204
    for series_uid in (series_a, series_b):
        assert client.delete(f"/series/{series_uid}").status_code == 204
    assert client.delete(f"/studies/{study_uid}").status_code == 204
    assert client.delete(f"/patients/TEST-HOSPITAL/{patient_code}").status_code == 204


def testAdminDataNodeViewAndExplicitOrphanCleanup(client):
    nodes = client.get("/admin/cluster/datanodes")
    assert nodes.status_code == 200 and len(nodes.json()["nodes"]) >= 2
    refreshed = client.post("/admin/cluster/datanodes/refresh")
    assert refreshed.status_code == 200
    orphan = f"/pacs/reconcile-test-{uuid.uuid4().hex}.tmp"
    storage.put(orphan, b"synthetic orphan")
    report = client.post("/admin/storage/reconcile", json={})
    assert report.status_code == 200 and report.json()["dry_run"] is True
    assert any(item["issue"] == "orphan_file" for item in report.json()["issues"])
    assert storage.exists(orphan)
    storage.delete(orphan)
    with openGlobalSession() as session:
        audit = session.scalar(select(AuditLog).where(AuditLog.action == "storage.reconcile").order_by(AuditLog.id.desc()).limit(1))
    assert audit is not None and audit.details["dry_run"] is True


def testAdminCanAddDecommissionAndRecommissionDataNode(client):
    overview = client.get("/admin/cluster/overview")
    assert overview.status_code == 200
    assert {"backend", "namenode", "dbms1", "dbms2"}.issubset({item["service_id"] for item in overview.json()["services"]})

    def waitForOperation(operation_id: str):
        for _ in range(150):
            response = client.get(f"/admin/cluster/operations/{operation_id}")
            assert response.status_code == 200
            operation = response.json()
            if operation["status"] in {"completed", "refused", "failed"}:
                return operation
            time.sleep(2)
        pytest.fail("DataNode operation did not finish before the integration timeout")

    initial_nodes = client.get("/admin/cluster/datanodes").json()["nodes"]
    candidate = next((item for item in initial_nodes if item["name"].split(":", 1)[0] not in {"datanode1", "datanode2"} and (item["available"] or item["state"] == "Decommissioned")), None)
    if candidate is None:
        added = client.post("/admin/cluster/datanodes")
        assert added.status_code == 202, added.json()
        node_id = added.json()["node_id"]
        assert waitForOperation(added.json()["operation_id"])["status"] == "completed"
    else:
        node_id = candidate["name"].split(":", 1)[0]
        if candidate["state"] == "Decommissioned":
            recovered = client.post(f"/admin/cluster/datanodes/{node_id}/recommission")
            assert recovered.status_code == 202
            assert waitForOperation(recovered.json()["operation_id"])["status"] == "completed"

    decommissioned = client.post(f"/admin/cluster/datanodes/{node_id}/decommission")
    assert decommissioned.status_code == 202
    decommission_result = waitForOperation(decommissioned.json()["operation_id"])
    assert decommission_result["status"] == "completed", decommission_result

    recommissioned = client.post(f"/admin/cluster/datanodes/{node_id}/recommission")
    assert recommissioned.status_code == 202
    assert waitForOperation(recommissioned.json()["operation_id"])["status"] == "completed"
    nodes = client.get("/admin/cluster/datanodes")
    assert nodes.status_code == 200
    node = next(item for item in nodes.json()["nodes"] if item["name"].startswith(node_id + ":"))
    assert node["available"] is True and node["state"] == "In Service"
    with openGlobalSession() as session:
        actions = {row.action for row in session.scalars(select(AuditLog).where(AuditLog.action.in_(["cluster.datanode.add", "cluster.datanode.decommission", "cluster.datanode.recommission"]))).all()}
    assert {"cluster.datanode.add", "cluster.datanode.decommission", "cluster.datanode.recommission"}.issubset(actions)
