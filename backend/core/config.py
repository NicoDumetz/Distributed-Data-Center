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
    dicom_default_issuer: str
    max_dicom_upload_bytes: int
    auth_jwt_secret: str
    auth_token_expire_minutes: int
    expected_datanodes: int


def loadSettings() -> Settings:
    return Settings(
        hdfs_webhdfs_url=os.getenv("HDFS_WEBHDFS_URL", "http://localhost:9870").rstrip("/"),
        hdfs_webhdfs_user=os.getenv("HDFS_WEBHDFS_USER", "hadoop"),
        hdfs_webhdfs_timeout=float(os.getenv("HDFS_WEBHDFS_TIMEOUT", "10")),
        hdfs_datanode1_port=int(os.getenv("HDFS_DATANODE1_PORT", "19864")),
        hdfs_datanode2_port=int(os.getenv("HDFS_DATANODE2_PORT", "19865")),
        dicom_default_issuer=os.getenv("DICOM_DEFAULT_ISSUER", "DEMO-HOSPITAL"),
        max_dicom_upload_bytes=256 * 1024 * 1024,
        auth_jwt_secret=os.getenv("AUTH_JWT_SECRET", ""),
        auth_token_expire_minutes=int(os.getenv("AUTH_TOKEN_EXPIRE_MINUTES", "30")),
        expected_datanodes=int(os.getenv("HDFS_EXPECTED_DATANODES", "2")),
    )
