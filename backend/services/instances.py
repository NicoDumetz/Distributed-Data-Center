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

from datetime import date, datetime, time
from hashlib import sha256
import io
import logging
from pathlib import PurePosixPath
import pydicom
from pydicom.uid import UID
from sqlalchemy.exc import IntegrityError
from backend.core.errors import DuplicateResource, InvalidRequest, ResourceNotFound, ServiceUnavailable
from backend.core.config import loadSettings
from backend.db.connection import openClinicalSessions, openPatientSession
from backend.db.models import Instance, Patient, Series, Study
from backend.db.repositories.instances import deleteInstance as deleteInstanceRow, getWithIdentity, insertInstance, listInstances
from backend.db.repositories.instances import updateStorageState
from backend.db.repositories.patients import getByIdentity, insertPatient
from backend.db.sharding import DatabaseFragment, normalizePatientIdentity, selectPatientFragment
from backend.schemas.common import Page
from backend.schemas.instances import InstanceDetailResponse, InstanceListItem, InstanceUploadResponse
from backend.services.patients import normalizeIdentity
from backend.services.pagination import createPage, validatePage
from backend.storage import storage
from backend.storage.webhdfs import HdfsFileNotFound

logger = logging.getLogger(__name__)
settings = loadSettings()
MAX_UPLOAD_BYTES = settings.max_dicom_upload_bytes


def dicomText(dataset, name: str, required: bool = False, max_length: int | None = None) -> str | None:
    value = dataset.get(name)
    text = str(value).strip() if value is not None else ""
    if not text and required:
        raise InvalidRequest(f"DICOM attribute {name} is required")
    if max_length is not None and len(text) > max_length:
        raise InvalidRequest(f"DICOM attribute {name} exceeds {max_length} characters")
    return text or None


def dicomDate(dataset, name: str) -> date | None:
    value = dicomText(dataset, name)
    if value is None:
        return None
    try:
        return datetime.strptime(value, "%Y%m%d").date()
    except ValueError as error:
        raise InvalidRequest(f"DICOM attribute {name} is not a valid date") from error


def dicomTime(dataset, name: str) -> time | None:
    value = dicomText(dataset, name)
    if value is None:
        return None
    try:
        whole, _, fraction = value.partition(".")
        digits = whole.ljust(6, "0")
        return time(int(digits[:2]), int(digits[2:4]), int(digits[4:6]), int((fraction + "000000")[:6]))
    except ValueError as error:
        raise InvalidRequest(f"DICOM attribute {name} is not a valid time") from error


def dicomUid(dataset, name: str) -> str:
    value = dicomText(dataset, name, True)
    uid = UID(value)
    if not uid.is_valid:
        raise InvalidRequest(f"DICOM attribute {name} is not a valid UID")
    return str(uid)


def dicomInt(dataset, name: str) -> int | None:
    value = dicomText(dataset, name)
    if value is None:
        return None
    try:
        return int(value)
    except ValueError as error:
        raise InvalidRequest(f"DICOM attribute {name} is not an integer") from error


def makeHdfsPath(issuer: str, patient_code: str, study_uid: str, series_uid: str, sop_uid: str) -> str:
    identity_key = sha256(f"{issuer}\0{patient_code}".encode("utf-8")).hexdigest()
    return str(PurePosixPath("/pacs", identity_key, study_uid, series_uid, f"{sop_uid}.dcm"))


def toInstanceResponse(row: tuple) -> InstanceDetailResponse:
    instance, study_uid, issuer, code = row
    return InstanceDetailResponse(sop_instance_uid=instance.sop_instance_uid, series_instance_uid=instance.series_instance_uid, study_instance_uid=study_uid, issuer_of_patient_id=issuer, patient_code=code, sop_class_uid=instance.sop_class_uid, instance_number=instance.instance_number, transfer_syntax_uid=instance.transfer_syntax_uid, hdfs_path=instance.hdfs_path, size_bytes=instance.size_bytes, sha256=instance.sha256, storage_state=instance.storage_state, received_at=instance.received_at)


def readDicom(content: bytes) -> dict[str, object]:
    try:
        dataset = pydicom.dcmread(io.BytesIO(content), stop_before_pixels=True, force=False)
    except (pydicom.errors.InvalidDicomError, OSError, ValueError) as error:
        raise InvalidRequest("Uploaded file is not a valid DICOM Part 10 file") from error
    issuer = dicomText(dataset, "IssuerOfPatientID", max_length=128) or settings.dicom_default_issuer
    code = dicomText(dataset, "PatientID", True, 128)
    if not issuer:
        raise InvalidRequest("DICOM IssuerOfPatientID is required when DICOM_DEFAULT_ISSUER is empty")
    try:
        issuer, code = normalizePatientIdentity(issuer, "issuer_of_patient_id"), normalizePatientIdentity(code, "patient_code")
    except ValueError as error:
        raise InvalidRequest(str(error)) from error
    if len(issuer) > 128:
        raise InvalidRequest("DICOM issuer exceeds 128 characters")
    meta = dataset.file_meta
    return {
        "issuer": issuer, "code": code,
        "birth_date": dicomDate(dataset, "PatientBirthDate"), "sex": dicomText(dataset, "PatientSex", max_length=16),
        "study_uid": dicomUid(dataset, "StudyInstanceUID"), "study_id": dicomText(dataset, "StudyID", max_length=16),
        "accession_number": dicomText(dataset, "AccessionNumber", max_length=64), "study_date": dicomDate(dataset, "StudyDate"),
        "study_time": dicomTime(dataset, "StudyTime"), "study_description": dicomText(dataset, "StudyDescription", max_length=255),
        "series_uid": dicomUid(dataset, "SeriesInstanceUID"), "modality": dicomText(dataset, "Modality", True, 16),
        "series_number": dicomInt(dataset, "SeriesNumber"),
        "series_description": dicomText(dataset, "SeriesDescription", max_length=255), "body_part": dicomText(dataset, "BodyPartExamined", max_length=64),
        "sop_uid": dicomUid(dataset, "SOPInstanceUID"), "sop_class_uid": dicomUid(dataset, "SOPClassUID"),
        "instance_number": dicomInt(dataset, "InstanceNumber"),
        "transfer_syntax_uid": str(meta.TransferSyntaxUID) if meta and "TransferSyntaxUID" in meta else None,
    }


def findExistingInstance(sop_uid: str) -> tuple | None:
    with openClinicalSessions() as sessions:
        for session in sessions:
            found = getWithIdentity(session, sop_uid)
            if found is not None:
                return found
    return None


def markInstanceFailed(sop_uid: str, issuer: str, code: str) -> None:
    try:
        with openPatientSession(issuer, code) as session, session.begin():
            instance = session.get(Instance, sop_uid)
            if instance is not None:
                updateStorageState(session, instance, "FAILED")
    except Exception:
        logger.exception("Could not mark DICOM instance %s as FAILED", sop_uid)


def ensureCatalogRows(session, metadata: dict[str, object]) -> tuple[Patient, Series]:
    patient = getByIdentity(session, metadata["issuer"], metadata["code"])
    if patient is None:
        patient = insertPatient(session, metadata["issuer"], metadata["code"], metadata["birth_date"], metadata["sex"])
    study = session.get(Study, metadata["study_uid"])
    if study is None:
        study = Study(patient_id=patient.id, study_instance_uid=metadata["study_uid"], study_id=metadata["study_id"], accession_number=metadata["accession_number"], study_date=metadata["study_date"], study_time=metadata["study_time"], description=metadata["study_description"])
        session.add(study)
        session.flush()
    elif study.patient_id != patient.id:
        raise DuplicateResource("DICOM Study Instance UID is already associated with another patient")
    series = session.get(Series, metadata["series_uid"])
    if series is None:
        series = Series(series_instance_uid=metadata["series_uid"], study_instance_uid=study.study_instance_uid, modality=metadata["modality"], series_number=metadata["series_number"], description=metadata["series_description"], body_part_examined=metadata["body_part"])
        session.add(series)
        session.flush()
    elif series.study_instance_uid != study.study_instance_uid:
        raise DuplicateResource("DICOM Series Instance UID is already associated with another examination")
    return patient, series


def createInstance(content: bytes) -> InstanceUploadResponse:
    if len(content) > MAX_UPLOAD_BYTES:
        raise InvalidRequest("DICOM upload exceeds the 256 MiB local limit")
    metadata = readDicom(content)
    target_fragment = selectPatientFragment(metadata["issuer"], metadata["code"])
    sop_uid = metadata["sop_uid"]
    digest = sha256(content).hexdigest()
    existing = findExistingInstance(sop_uid)
    if existing is not None:
        instance, _, existing_issuer, existing_code = existing
        if instance.sha256 != digest:
            raise DuplicateResource("SOP Instance UID already exists with different file content")
        if instance.storage_state == "STORED":
            existing_content = storage.readIfExists(instance.hdfs_path)
            if existing_content is not None and sha256(existing_content).hexdigest() == digest:
                return InstanceUploadResponse(already_existed=True, instance=toInstanceResponse(existing))
            markInstanceFailed(sop_uid, existing_issuer, existing_code)
    hdfs_path = makeHdfsPath(metadata["issuer"], metadata["code"], metadata["study_uid"], metadata["series_uid"], sop_uid)
    with openClinicalSessions() as sessions:
        for fragment, session in zip(DatabaseFragment, sessions):
            if fragment is not target_fragment and (session.get(Study, metadata["study_uid"]) is not None or session.get(Series, metadata["series_uid"]) is not None):
                raise DuplicateResource("DICOM examination or series UID already exists in another patient fragment")
    try:
        with openPatientSession(metadata["issuer"], metadata["code"]) as session, session.begin():
            patient, series = ensureCatalogRows(session, metadata)
            instance = session.get(Instance, sop_uid)
            if instance is None:
                instance = insertInstance(session, sop_instance_uid=sop_uid, series_instance_uid=series.series_instance_uid, sop_class_uid=metadata["sop_class_uid"], instance_number=metadata["instance_number"], transfer_syntax_uid=metadata["transfer_syntax_uid"], hdfs_path=hdfs_path, size_bytes=len(content), sha256=digest, storage_state="PENDING")
            elif instance.sha256 != digest:
                raise DuplicateResource("SOP Instance UID already exists with different file content")
            else:
                updateStorageState(session, instance, "PENDING")
            row = (instance, metadata["study_uid"], patient.issuer_of_patient_id, patient.patient_code)
    except IntegrityError as error:
        raise DuplicateResource("A DICOM study, series or instance identifier already exists") from error
    try:
        storage.put(hdfs_path, content)
        with openPatientSession(metadata["issuer"], metadata["code"]) as session, session.begin():
            saved = session.get(Instance, sop_uid)
            if saved is None:
                raise ResourceNotFound("Instance metadata disappeared after HDFS upload")
            updateStorageState(session, saved, "STORED")
            session.refresh(saved)
            row = (saved, metadata["study_uid"], metadata["issuer"], metadata["code"])
    except Exception as error:
        logger.exception("DICOM instance storage failed for SOP Instance UID %s", sop_uid)
        try:
            with openPatientSession(metadata["issuer"], metadata["code"]) as session, session.begin():
                saved = session.get(Instance, sop_uid)
                if saved is not None:
                    updateStorageState(session, saved, "FAILED")
        except Exception:
            logger.exception("Could not mark DICOM instance %s as FAILED", sop_uid)
        try:
            storage.delete(hdfs_path)
        except Exception:
            logger.exception("Could not clean partial HDFS data for SOP Instance UID %s", sop_uid)
        if isinstance(error, (DuplicateResource, ResourceNotFound)):
            raise
        raise ServiceUnavailable("DICOM metadata is recorded as FAILED because HDFS storage did not complete") from error
    return InstanceUploadResponse(already_existed=existing is not None, instance=toInstanceResponse(row))


def retryFailedInstance(content: bytes, sop_uid: str) -> str:
    if len(content) > MAX_UPLOAD_BYTES:
        raise InvalidRequest("DICOM upload exceeds the configured instance-size limit")
    metadata = readDicom(content)
    if metadata["sop_uid"] != sop_uid:
        raise InvalidRequest("Uploaded DICOM SOP Instance UID does not match the requested UID")
    existing = findExistingInstance(sop_uid)
    if existing is None:
        raise ResourceNotFound("Instance not found")
    instance = existing[0]
    if sha256(content).hexdigest() != instance.sha256:
        raise DuplicateResource("Retry content does not match the registered SHA-256")
    if instance.storage_state not in {"PENDING", "FAILED"}:
        raise InvalidRequest("Only PENDING or FAILED instances can be retried")
    createInstance(content)
    return "STORED"


def listInstancePage(study_uid: str | None, series_uid: str | None, issuer: str | None, code: str | None, offset: int, limit: int) -> Page[InstanceListItem]:
    validatePage(offset, limit)
    if (issuer is None) != (code is None):
        raise InvalidRequest("issuer_of_patient_id and patient_code must be provided together")
    candidate_limit = offset + limit
    if issuer is not None and code is not None:
        issuer, code = normalizeIdentity(issuer, code)
        with openPatientSession(issuer, code) as session:
            found = [listInstances(session, study_uid, series_uid, issuer, code, candidate_limit)]
    else:
        with openClinicalSessions() as sessions:
            found = [listInstances(session, study_uid, series_uid, None, None, candidate_limit) for session in sessions]
    rows = sorted((row for result, _ in found for row in result), key=lambda row: row[0].sop_instance_uid)
    items = [InstanceListItem(sop_instance_uid=item.sop_instance_uid, series_instance_uid=item.series_instance_uid, study_instance_uid=study, issuer_of_patient_id=issuer_name, patient_code=patient_code, size_bytes=item.size_bytes, storage_state=item.storage_state, received_at=item.received_at) for item, study, issuer_name, patient_code in rows]
    return createPage(items, sum(total for _, total in found), offset, limit)


def getInstance(sop_uid: str) -> InstanceDetailResponse:
    row = findExistingInstance(sop_uid)
    if row is None:
        raise ResourceNotFound("Instance not found")
    return toInstanceResponse(row)


def getInstanceFile(sop_uid: str) -> tuple[bytes, str]:
    row = findExistingInstance(sop_uid)
    if row is None:
        raise ResourceNotFound("Instance not found")
    instance, _, issuer, code = row
    if instance.storage_state != "STORED":
        raise ServiceUnavailable("DICOM instance file is not currently stored")
    try:
        content = storage.read(instance.hdfs_path)
    except HdfsFileNotFound as error:
        markInstanceFailed(sop_uid, issuer, code)
        raise ServiceUnavailable("DICOM instance metadata exists but its HDFS file is missing") from error
    if sha256(content).hexdigest() != instance.sha256:
        logger.error("DICOM integrity check failed for SOP Instance UID %s", sop_uid)
        markInstanceFailed(sop_uid, issuer, code)
        raise ServiceUnavailable("DICOM instance failed its stored SHA-256 integrity check")
    return content, sop_uid


def deleteInstance(sop_uid: str) -> None:
    row = findExistingInstance(sop_uid)
    if row is None:
        raise ResourceNotFound("Instance not found")
    instance, _, issuer, code = row
    content = None
    try:
        content = storage.readIfExists(instance.hdfs_path)
        storage.delete(instance.hdfs_path)
        with openPatientSession(issuer, code) as session, session.begin():
            saved = session.get(Instance, sop_uid)
            if saved is not None:
                deleteInstanceRow(session, saved)
                session.flush()
    except Exception as error:
        if content is not None:
            try:
                storage.put(instance.hdfs_path, content)
            except Exception:
                logger.exception("Could not restore HDFS file for SOP Instance UID %s after delete failure", sop_uid)
        logger.exception("DICOM instance deletion failed for SOP Instance UID %s", sop_uid)
        raise ServiceUnavailable("Instance deletion did not complete; the operation was rolled back where possible") from error
