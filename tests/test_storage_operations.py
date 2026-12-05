# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : test_storage_operations.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

import io
import json
from contextlib import contextmanager
from hashlib import sha256
from types import SimpleNamespace
import pytest
from pydicom.dataset import FileDataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, SecondaryCaptureImageStorage, generate_uid
from backend.core.errors import DuplicateResource
from backend.schemas.operations import ReconcileRequest
from backend.services import instances, reconciliation
from backend.storage import webhdfs
from backend.storage.webhdfs import WebHdfsStorage


def makeDicom():
    uid = generate_uid()
    meta = FileMetaDataset()
    meta.MediaStorageSOPClassUID = SecondaryCaptureImageStorage
    meta.MediaStorageSOPInstanceUID = uid
    meta.TransferSyntaxUID = ExplicitVRLittleEndian
    stream = io.BytesIO()
    dataset = FileDataset(stream, {}, file_meta=meta, preamble=b"\0" * 128)
    dataset.PatientID = "SYNTHETIC"
    dataset.IssuerOfPatientID = "TEST-HOSPITAL"
    dataset.StudyInstanceUID = generate_uid()
    dataset.SeriesInstanceUID = generate_uid()
    dataset.SOPInstanceUID = uid
    dataset.SOPClassUID = SecondaryCaptureImageStorage
    dataset.Modality = "CT"
    dataset.save_as(stream, enforce_file_format=True)
    return stream.getvalue(), uid


def testRetryRequiresMatchingUidHashAndFailedState(monkeypatch):
    payload, uid = makeDicom()
    row = SimpleNamespace(sha256=sha256(payload).hexdigest(), storage_state="FAILED")
    monkeypatch.setattr(instances, "findExistingInstance", lambda _uid: (row, None, None, None))
    monkeypatch.setattr(instances, "createInstance", lambda _content: None)
    assert instances.retryFailedInstance(payload, uid) == "STORED"
    with pytest.raises(DuplicateResource):
        instances.retryFailedInstance(payload + b"x", uid)


def testReconcileDryRunFindsMissingAndOrphanWithoutMutating(monkeypatch):
    instance = SimpleNamespace(sop_instance_uid="2.25.1", hdfs_path="/pacs/x/a.dcm", sha256="bad", storage_state="FAILED")
    mismatch = SimpleNamespace(sop_instance_uid="2.25.2", hdfs_path="/pacs/x/b.dcm", sha256=sha256(b"expected").hexdigest(), storage_state="STORED")
    rows = [(instance, "study", "issuer", "patient"), (mismatch, "study", "issuer", "patient")]

    class FakeSession:
        pass

    first_session = []

    @contextmanager
    def sessions():
        first = FakeSession()
        first_session.append(first)
        yield (first, FakeSession())

    monkeypatch.setattr(reconciliation, "openClinicalSessions", sessions)
    monkeypatch.setattr(reconciliation, "listAllWithIdentity", lambda session: rows if session is first_session[0] else [])
    monkeypatch.setattr(reconciliation.storage, "listPacsFiles", lambda: {"/pacs/x/orphan.dcm"})
    monkeypatch.setattr(reconciliation.storage, "readIfExists", lambda path: None if path == instance.hdfs_path else b"different")
    result = reconciliation.reconcileStorage(ReconcileRequest())
    assert result.dry_run and {item.issue for item in result.issues} == {"missing", "hash_mismatch", "orphan_file"}
    assert {item.action for item in result.issues} == {"would_mark_failed", "unreferenced"}


def testReconcileDeletesOnlyAfterExplicitRequest(monkeypatch):
    class FakeSession:
        pass

    @contextmanager
    def sessions():
        yield (FakeSession(), FakeSession())

    deleted = []
    orphan = "/pacs/synthetic-orphan.dcm"
    monkeypatch.setattr(reconciliation, "openClinicalSessions", sessions)
    monkeypatch.setattr(reconciliation, "listAllWithIdentity", lambda _session: [])
    monkeypatch.setattr(reconciliation.storage, "listPacsFiles", lambda: {orphan})
    monkeypatch.setattr(reconciliation.storage, "delete", lambda path: deleted.append(path))
    identifier = sha256(orphan.encode()).hexdigest()
    result = reconciliation.reconcileStorage(ReconcileRequest(dry_run=False, delete_orphan_ids=[identifier]))
    assert deleted == [orphan]
    assert result.issues[0].action == "deleted"


def testDataNodeSnapshotIncludesStateAndBlockCount(monkeypatch):
    storage = WebHdfsStorage.__new__(WebHdfsStorage)
    monkeypatch.setattr(storage, "listDataNodes", lambda: {"worker:9866": {"xferaddr": "worker:9866", "adminState": "In Service", "numBlocks": 4, "available": True}, "dead:9866": {"numBlocks": 0, "available": False}})
    monkeypatch.setattr(storage, "dataNodeMetrics", lambda _name: {"status": "unavailable", "observed_at": None})
    checked_at, nodes = storage.readDataNodeSnapshot()
    assert checked_at.tzinfo is not None
    assert [(node["name"], node["state"], node["block_count"]) for node in nodes] == [("dead:9866", "Dead", 0), ("worker:9866", "In Service", 4)]
    assert nodes[1]["hadoop_metrics_status"] == "unavailable"


def testDataNodeJmxParserIncludesDeadAndDecommissioned(monkeypatch):
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            beans = [{"LiveNodes": json.dumps({"live": {"adminState": "In Service", "numBlocks": 1}}), "DeadNodes": json.dumps({"dead": {"numBlocks": 0}}), "DecomNodes": json.dumps({"decom": {"adminState": "Decommissioned", "numBlocks": 2}})}]
            return json.dumps({"beans": beans}).encode()

    storage = WebHdfsStorage.__new__(WebHdfsStorage)
    storage.base_url = "http://namenode"
    storage.timeout = 1
    monkeypatch.setattr(webhdfs, "urlopen", lambda *_args, **_kwargs: Response())
    nodes = storage.listDataNodes()
    assert nodes["live"]["available"] is True
    assert nodes["dead"]["available"] is False
    assert nodes["decom"]["available"] is False


def testNameNodeMetricsPreserveMissingValues(monkeypatch):
    storage = WebHdfsStorage.__new__(WebHdfsStorage)
    beans = {
        "Hadoop:service=NameNode,name=FSNamesystemState": {"CapacityTotal": 100, "CapacityUsed": 20, "CapacityRemaining": 80, "NumLiveDataNodes": 2, "NumDeadDataNodes": 0, "UnderReplicatedBlocks": 0, "PendingReplicationBlocks": 0},
        "Hadoop:service=NameNode,name=NameNodeInfo": {"NumberOfMissingBlocks": 0, "TotalBlocks": 3, "Safemode": ""},
    }
    monkeypatch.setattr(storage, "_jmxBean", lambda query: beans[query])
    result = storage.nameNodeMetrics()
    assert result["status"] == "ok" and result["capacity_total_bytes"] == 100 and result["missing_blocks"] == 0
    beans["Hadoop:service=NameNode,name=FSNamesystemState"].pop("CapacityUsed")
    partial = storage.nameNodeMetrics()
    assert partial["status"] == "partial" and partial["capacity_used_bytes"] is None
