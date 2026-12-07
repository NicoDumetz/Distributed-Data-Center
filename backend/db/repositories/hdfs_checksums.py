# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : hdfs_checksums.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Monday December 07 2026
#
# ===========================================================================

from backend.db.connection import openGlobalSession
from backend.db.models import HdfsContentChecksum


def getHdfsChecksum(path: str) -> HdfsContentChecksum | None:
    with openGlobalSession() as session:
        return session.get(HdfsContentChecksum, path)


def saveHdfsChecksum(path: str, source_sha256: str, file_length: int, hdfs_checksum: dict[str, str]) -> None:
    with openGlobalSession() as session, session.begin():
        row = session.get(HdfsContentChecksum, path)
        if row is None:
            row = HdfsContentChecksum(hdfs_path=path, source_sha256=source_sha256, file_length=file_length, hdfs_checksum_algorithm=hdfs_checksum["algorithm"], hdfs_checksum_bytes=hdfs_checksum["bytes"])
            session.add(row)
        else:
            row.source_sha256, row.file_length = source_sha256, file_length
            row.hdfs_checksum_algorithm, row.hdfs_checksum_bytes = hdfs_checksum["algorithm"], hdfs_checksum["bytes"]
