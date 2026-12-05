# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : config.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Saturday December 05 2026
#
# ===========================================================================

from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Settings:
    hdfs_webhdfs_url: str
    hdfs_webhdfs_user: str
    hdfs_webhdfs_timeout: float
    hdfs_datanode1_port: int
    hdfs_datanode2_port: int
    hdfs_datanode3_port: int
    hdfs_max_datanodes: int
    hdfs_replication_factor: int
    docker_manager_url: str
    docker_manager_token: str
    docker_manager_timeout: float
    cluster_operation_timeout_seconds: int
    cluster_operation_poll_seconds: float
    cluster_operation_lock_seconds: int
    dicom_default_issuer: str
    max_dicom_upload_bytes: int
    max_archive_files: int
    max_archive_bytes: int
    max_archive_uncompressed_bytes: int
    auth_jwt_secret: str
    auth_token_expire_minutes: int
    expected_datanodes: int

    def __post_init__(self) -> None:
        limits = (self.max_dicom_upload_bytes, self.max_archive_files, self.max_archive_bytes, self.max_archive_uncompressed_bytes)
        if any(limit <= 0 for limit in limits):
            raise ValueError("DICOM upload and archive limits must be positive integers")
        if not 2 <= self.hdfs_max_datanodes <= 8 or not 1 <= self.hdfs_replication_factor <= 8:
            raise ValueError("HDFS node and replication settings are outside the supported range")
        if self.hdfs_max_datanodes < self.hdfs_replication_factor or self.cluster_operation_timeout_seconds <= 0 or self.cluster_operation_poll_seconds <= 0 or self.cluster_operation_lock_seconds <= self.cluster_operation_timeout_seconds:
            raise ValueError("HDFS operation settings are inconsistent")


def loadSettings() -> Settings:
    return Settings(
        hdfs_webhdfs_url=os.getenv("HDFS_WEBHDFS_URL", "http://localhost:9870").rstrip("/"),
        hdfs_webhdfs_user=os.getenv("HDFS_WEBHDFS_USER", "hadoop"),
        hdfs_webhdfs_timeout=float(os.getenv("HDFS_WEBHDFS_TIMEOUT", "10")),
        hdfs_datanode1_port=int(os.getenv("HDFS_DATANODE1_PORT", "19864")),
        hdfs_datanode2_port=int(os.getenv("HDFS_DATANODE2_PORT", "19865")),
        hdfs_datanode3_port=int(os.getenv("HDFS_DATANODE3_PORT", "19866")),
        hdfs_max_datanodes=int(os.getenv("HDFS_MAX_DATANODES", "4")),
        hdfs_replication_factor=int(os.getenv("HDFS_REPLICATION_FACTOR", "2")),
        docker_manager_url=os.getenv("DOCKER_MANAGER_URL", "http://127.0.0.1:19090").rstrip("/"),
        docker_manager_token=os.getenv("DOCKER_MANAGER_TOKEN", ""),
        docker_manager_timeout=float(os.getenv("DOCKER_MANAGER_TIMEOUT", "5")),
        cluster_operation_timeout_seconds=int(os.getenv("HDFS_CLUSTER_OPERATION_TIMEOUT", "180")),
        cluster_operation_poll_seconds=float(os.getenv("HDFS_CLUSTER_OPERATION_POLL", "2")),
        cluster_operation_lock_seconds=int(os.getenv("HDFS_CLUSTER_OPERATION_LOCK_SECONDS", "360")),
        dicom_default_issuer=os.getenv("DICOM_DEFAULT_ISSUER", "DEMO-HOSPITAL"),
        max_dicom_upload_bytes=int(os.getenv("DICOM_MAX_INSTANCE_BYTES", str(256 * 1024 * 1024))),
        max_archive_files=int(os.getenv("DICOM_ARCHIVE_MAX_FILES", "500")),
        max_archive_bytes=int(os.getenv("DICOM_ARCHIVE_MAX_BYTES", str(512 * 1024 * 1024))),
        max_archive_uncompressed_bytes=int(os.getenv("DICOM_ARCHIVE_MAX_UNCOMPRESSED_BYTES", str(2 * 1024 * 1024 * 1024))),
        auth_jwt_secret=os.getenv("AUTH_JWT_SECRET", ""),
        auth_token_expire_minutes=int(os.getenv("AUTH_TOKEN_EXPIRE_MINUTES", "30")),
        expected_datanodes=int(os.getenv("HDFS_EXPECTED_DATANODES", "2")),
    )
