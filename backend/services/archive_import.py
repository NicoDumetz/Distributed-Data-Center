# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : archive_import.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

from dataclasses import dataclass
from hashlib import sha256
from pathlib import PurePosixPath
import stat
import logging
import tempfile
import zipfile
from pathlib import Path
from backend.core.config import loadSettings
from backend.core.errors import ArchiveImportConflict, InvalidRequest
from backend.schemas.operations import ArchiveInstanceResult, StudyArchiveImportResponse
from backend.services.instances import createInstance, findExistingInstance, readDicom

logger = logging.getLogger(__name__)


@dataclass
class StagedInstance:
    path: Path
    metadata: dict[str, object]
    digest: str
    size: int


def isIgnored(name: str) -> bool:
    parts = PurePosixPath(name).parts
    return "__MACOSX" in parts or any(part == ".DS_Store" or part.startswith("._") for part in parts)


def validateMember(info: zipfile.ZipInfo) -> None:
    name = info.filename
    path = PurePosixPath(name)
    mode = info.external_attr >> 16
    if name.startswith(("/", "\\")) or "\\" in name or ":" in name or "\x00" in name or any(part in {"..", ""} for part in path.parts):
        raise InvalidRequest("ZIP contains an unsafe member path")
    file_type = stat.S_IFMT(mode)
    if stat.S_ISLNK(mode) or file_type not in {0, stat.S_IFREG, stat.S_IFDIR}:
        raise InvalidRequest("ZIP contains a link or unsupported file type")
    if info.flag_bits & 1:
        raise InvalidRequest("Encrypted ZIP entries are not supported")


def stageArchive(content: bytes, directory: Path) -> list[StagedInstance]:
    settings = loadSettings()
    if not content or len(content) > settings.max_archive_bytes:
        raise InvalidRequest("ZIP archive is empty or exceeds the configured compressed-size limit")
    staged, total_size = [], 0
    (directory / "upload.zip").write_bytes(content)
    try:
        archive = zipfile.ZipFile(directory / "upload.zip")
    except (zipfile.BadZipFile, OSError) as error:
        raise InvalidRequest("Uploaded archive is not a valid ZIP file") from error
    with archive:
        infos = archive.infolist()
        if len(infos) > settings.max_archive_files:
            raise InvalidRequest("ZIP archive contains too many entries")
        seen_names = set()
        for info in infos:
            validateMember(info)
            if info.filename in seen_names:
                raise InvalidRequest("ZIP contains duplicate entry names")
            seen_names.add(info.filename)
            if info.is_dir() or isIgnored(info.filename) or PurePosixPath(info.filename).name.upper() == "DICOMDIR":
                continue
            total_size += info.file_size
            if total_size > settings.max_archive_uncompressed_bytes:
                raise InvalidRequest("ZIP archive exceeds a configured uncompressed-size limit")
            if info.file_size > settings.max_dicom_upload_bytes:
                raise InvalidRequest("ZIP member exceeds the configured instance-size limit")
            destination = directory / f"instance-{len(staged):06d}.dcm"
            digest, written = sha256(), 0
            try:
                with archive.open(info) as source, destination.open("wb") as target:
                    while chunk := source.read(1024 * 1024):
                        written += len(chunk)
                        if written > settings.max_dicom_upload_bytes or written > info.file_size:
                            raise InvalidRequest("ZIP member exceeds the configured instance-size limit")
                        digest.update(chunk)
                        target.write(chunk)
            except (zipfile.BadZipFile, NotImplementedError, RuntimeError, OSError, EOFError) as error:
                raise InvalidRequest("ZIP entry could not be safely decompressed") from error
            if written != info.file_size:
                raise InvalidRequest("ZIP entry size does not match its directory record")
            content_bytes = destination.read_bytes()
            staged.append(StagedInstance(destination, readDicom(content_bytes), digest.hexdigest(), written))
    if not staged:
        raise InvalidRequest("ZIP archive contains no DICOM instances")
    return staged


def preflightDuplicates(staged: list[StagedInstance]) -> tuple[set[str], set[str]]:
    duplicates, conflicts = set(), []
    for item in staged:
        existing = findExistingInstance(item.metadata["sop_uid"])
        if existing is None:
            continue
        instance = existing[0]
        if instance.sha256 != item.digest:
            conflicts.append(item.metadata["sop_uid"])
        else:
            duplicates.add(item.metadata["sop_uid"])
    return duplicates, set(conflicts)


def importStudyArchive(content: bytes) -> StudyArchiveImportResponse:
    with tempfile.TemporaryDirectory(prefix="mini-pacs-import-") as temporary:
        staged = stageArchive(content, Path(temporary))
        identities = {(item.metadata["issuer"], item.metadata["code"]) for item in staged}
        studies = {item.metadata["study_uid"] for item in staged}
        uids = [item.metadata["sop_uid"] for item in staged]
        if len(identities) != 1 or len(studies) != 1:
            raise InvalidRequest("ZIP must contain instances for exactly one patient and one study")
        if len(uids) != len(set(uids)):
            raise InvalidRequest("ZIP contains duplicate SOP Instance UIDs")
        duplicates, conflicts = preflightDuplicates(staged)
        if conflicts:
            report = StudyArchiveImportResponse(study_instance_uid=next(iter(studies)), series_count=len({item.metadata["series_uid"] for item in staged}), imported_count=0, duplicate_count=len(duplicates), failed_count=len(staged) - len(duplicates), instances=[ArchiveInstanceResult(sop_instance_uid=item.metadata["sop_uid"], result="duplicate_ignored" if item.metadata["sop_uid"] in duplicates else "failed", reason=None if item.metadata["sop_uid"] in duplicates else "UID_CONTENT_CONFLICT" if item.metadata["sop_uid"] in conflicts else "IMPORT_ABORTED_CONFLICT") for item in staged])
            raise ArchiveImportConflict("Archive contains SOP Instance UIDs with conflicting content", report)
        outcomes, failed = [], False
        for item in staged:
            uid = item.metadata["sop_uid"]
            if uid in duplicates:
                outcomes.append(ArchiveInstanceResult(sop_instance_uid=uid, result="duplicate_ignored"))
            elif failed:
                outcomes.append(ArchiveInstanceResult(sop_instance_uid=uid, result="failed", reason="NOT_STARTED_AFTER_FAILURE"))
            else:
                try:
                    created = createInstance(item.path.read_bytes())
                    outcomes.append(ArchiveInstanceResult(sop_instance_uid=uid, result="duplicate_ignored" if created.already_existed else "imported"))
                except Exception:
                    logger.exception("Grouped DICOM import failed for SOP Instance UID %s", uid)
                    failed = True
                    outcomes.append(ArchiveInstanceResult(sop_instance_uid=uid, result="failed", reason="STORAGE_OR_CATALOG_FAILURE"))
        return StudyArchiveImportResponse(study_instance_uid=next(iter(studies)), series_count=len({item.metadata["series_uid"] for item in staged}), imported_count=sum(item.result == "imported" for item in outcomes), duplicate_count=sum(item.result == "duplicate_ignored" for item in outcomes), failed_count=sum(item.result == "failed" for item in outcomes), instances=outcomes)
