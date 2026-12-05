# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : test_archive_import.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

import io
import stat
import zipfile
from types import SimpleNamespace
import pytest
from pydicom.dataset import FileDataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, SecondaryCaptureImageStorage, generate_uid
from backend.core.errors import ArchiveImportConflict, InvalidRequest
from backend.services import archive_import


def makeDicom(patient="PATIENT-A", study=None, series=None, sop=None):
    sop = sop or generate_uid()
    metadata = FileMetaDataset()
    metadata.MediaStorageSOPClassUID = SecondaryCaptureImageStorage
    metadata.MediaStorageSOPInstanceUID = sop
    metadata.TransferSyntaxUID = ExplicitVRLittleEndian
    stream = io.BytesIO()
    dataset = FileDataset(stream, {}, file_meta=metadata, preamble=b"\0" * 128)
    dataset.PatientID = patient
    dataset.IssuerOfPatientID = "TEST-HOSPITAL"
    dataset.StudyInstanceUID = study or generate_uid()
    dataset.SeriesInstanceUID = series or generate_uid()
    dataset.SOPInstanceUID = sop
    dataset.SOPClassUID = SecondaryCaptureImageStorage
    dataset.Modality = "CT"
    dataset.save_as(stream, enforce_file_format=True)
    return stream.getvalue(), sop


def makeZip(*members):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for name, payload in members:
            archive.writestr(name, payload)
    return stream.getvalue()


def testImportMultipleSeriesAndIdenticalDuplicate(monkeypatch):
    study, series_a, series_b = generate_uid(), generate_uid(), generate_uid()
    first, first_uid = makeDicom(study=study, series=series_a)
    second, second_uid = makeDicom(study=study, series=series_b)
    monkeypatch.setattr(archive_import, "findExistingInstance", lambda _uid: None)
    imported = []
    monkeypatch.setattr(archive_import, "createInstance", lambda content: (imported.append(content), SimpleNamespace(already_existed=False))[1])
    result = archive_import.importStudyArchive(makeZip(("a.dcm", first), ("b.dcm", second)))
    assert result.series_count == 2 and result.imported_count == 2
    assert {item.sop_instance_uid for item in result.instances} == {first_uid, second_uid}
    monkeypatch.setattr(archive_import, "findExistingInstance", lambda _uid: (SimpleNamespace(sha256=archive_import.sha256(first).hexdigest()),))
    result = archive_import.importStudyArchive(makeZip(("a.dcm", first)))
    assert result.duplicate_count == 1 and len(imported) == 2


@pytest.mark.parametrize("payload", [b"", b"not-a-zip", makeZip(("folder/../bad.dcm", b"bad")), makeZip(("bad.dcm", b"bad"))])
def testRejectsInvalidOrUnsafeArchive(payload, monkeypatch):
    monkeypatch.setattr(archive_import, "findExistingInstance", lambda _uid: None)
    with pytest.raises(InvalidRequest):
        archive_import.importStudyArchive(payload)


def testRejectsMultiplePatientsOrStudiesAndRepeatedUid(monkeypatch):
    study, sop = generate_uid(), generate_uid()
    first, _ = makeDicom(study=study, sop=sop)
    different_patient, _ = makeDicom(patient="PATIENT-B", study=study)
    different_study, _ = makeDicom(study=generate_uid())
    monkeypatch.setattr(archive_import, "findExistingInstance", lambda _uid: None)
    for payload in (makeZip(("a", first), ("b", different_patient)), makeZip(("a", first), ("b", different_study)), makeZip(("a", first), ("b", first))):
        with pytest.raises(InvalidRequest):
            archive_import.importStudyArchive(payload)


def testLimitsSystemEntriesAndSymbolicLinks(monkeypatch):
    payload, _uid = makeDicom()
    archive = makeZip(("a.dcm", payload), ("__MACOSX/.DS_Store", b"ignored"), ("DICOMDIR", b"index"))
    monkeypatch.setattr(archive_import, "findExistingInstance", lambda _uid: None)
    with pytest.raises(InvalidRequest, match="no DICOM"):
        archive_import.importStudyArchive(makeZip(("__MACOSX/.DS_Store", b"ignored"), ("DICOMDIR", b"index")))
    monkeypatch.setenv("DICOM_ARCHIVE_MAX_FILES", "1")
    with pytest.raises(InvalidRequest, match="too many"):
        archive_import.importStudyArchive(archive)
    monkeypatch.setenv("DICOM_ARCHIVE_MAX_FILES", "500")
    monkeypatch.setenv("DICOM_ARCHIVE_MAX_BYTES", "1")
    with pytest.raises(InvalidRequest, match="compressed-size"):
        archive_import.importStudyArchive(archive)
    monkeypatch.setenv("DICOM_ARCHIVE_MAX_BYTES", str(512 * 1024 * 1024))
    monkeypatch.setenv("DICOM_ARCHIVE_MAX_UNCOMPRESSED_BYTES", "1")
    with pytest.raises(InvalidRequest, match="uncompressed"):
        archive_import.importStudyArchive(archive)
    monkeypatch.setenv("DICOM_ARCHIVE_MAX_UNCOMPRESSED_BYTES", str(2 * 1024 * 1024 * 1024))
    monkeypatch.setenv("DICOM_MAX_INSTANCE_BYTES", "1")
    with pytest.raises(InvalidRequest, match="instance-size"):
        archive_import.importStudyArchive(archive)
    monkeypatch.setenv("DICOM_MAX_INSTANCE_BYTES", str(256 * 1024 * 1024))
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as zipped:
        link = zipfile.ZipInfo("link")
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        zipped.writestr(link, "target")
    with pytest.raises(InvalidRequest, match="link"):
        archive_import.importStudyArchive(output.getvalue())


def testConflictPreflightAndMidImportFailure(monkeypatch):
    study = generate_uid()
    a, uid_a = makeDicom(study=study)
    b, uid_b = makeDicom(study=study)
    items = {uid_a: SimpleNamespace(sha256="different"), uid_b: SimpleNamespace(sha256="different")}
    monkeypatch.setattr(archive_import, "findExistingInstance", lambda uid: (items[uid],) if uid in items else None)
    called = []
    monkeypatch.setattr(archive_import, "createInstance", lambda content: called.append(content))
    with pytest.raises(ArchiveImportConflict) as caught:
        archive_import.importStudyArchive(makeZip(("a", a), ("b", b)))
    assert called == []
    assert caught.value.report.failed_count == 2
    monkeypatch.setattr(archive_import, "findExistingInstance", lambda _uid: None)
    monkeypatch.setattr(archive_import, "createInstance", lambda _content: (_ for _ in ()).throw(RuntimeError("synthetic failure")))
    result = archive_import.importStudyArchive(makeZip(("a", a), ("b", b)))
    assert result.failed_count == 2 and [item.result for item in result.instances] == ["failed", "failed"]
