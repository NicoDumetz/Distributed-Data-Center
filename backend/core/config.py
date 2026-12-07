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
    hdfs_datanode1_host: str
    hdfs_datanode2_host: str
    hdfs_datanode3_host: str
    hdfs_client_mode: str
    hdfs_safe_mode_wait_seconds: int
    hdfs_safe_mode_poll_seconds: float
    hdfs_retry_attempts: int
    hdfs_retry_backoff_seconds: float
    hdfs_max_datanodes: int
    hdfs_replication_factor: int
    docker_manager_url: str
    docker_manager_token: str
    docker_manager_timeout: float
    cluster_operation_timeout_seconds: int
    cluster_operation_poll_seconds: float
    cluster_operation_lock_seconds: int
    auth_jwt_secret: str
    auth_token_expire_minutes: int
    expected_datanodes: int

    def __post_init__(self) -> None:
        if not 2 <= self.hdfs_max_datanodes <= 8 or not 1 <= self.hdfs_replication_factor <= 8:
            raise ValueError("HDFS node and replication settings are outside the supported range")
        if self.hdfs_max_datanodes < self.hdfs_replication_factor or self.cluster_operation_timeout_seconds <= 0 or self.cluster_operation_poll_seconds <= 0 or self.cluster_operation_lock_seconds <= self.cluster_operation_timeout_seconds:
            raise ValueError("HDFS operation settings are inconsistent")
        if self.hdfs_client_mode not in {"host", "compose"} or self.hdfs_safe_mode_wait_seconds < 0 or self.hdfs_safe_mode_poll_seconds <= 0 or self.hdfs_retry_attempts < 1 or self.hdfs_retry_backoff_seconds < 0:
            raise ValueError("HDFS client mode, safe-mode wait or retry settings are invalid")


def loadSettings() -> Settings:
    client_mode = os.getenv("HDFS_CLIENT_MODE", "host").lower()
    internal = client_mode == "compose"
    return Settings(
        hdfs_webhdfs_url=os.getenv("HDFS_WEBHDFS_URL", "http://namenode:9870" if internal else "http://127.0.0.1:9870").rstrip("/"),
        hdfs_webhdfs_user=os.getenv("HDFS_WEBHDFS_USER", "hadoop"),
        hdfs_webhdfs_timeout=float(os.getenv("HDFS_WEBHDFS_TIMEOUT", "10")),
        hdfs_datanode1_port=int(os.getenv("HDFS_DATANODE1_PORT", "9864" if internal else "19864")),
        hdfs_datanode2_port=int(os.getenv("HDFS_DATANODE2_PORT", "9864" if internal else "19865")),
        hdfs_datanode3_port=int(os.getenv("HDFS_DATANODE3_PORT", "9864" if internal else "19866")),
        hdfs_datanode1_host=os.getenv("HDFS_DATANODE1_HOST", "datanode1" if internal else "127.0.0.1"),
        hdfs_datanode2_host=os.getenv("HDFS_DATANODE2_HOST", "datanode2" if internal else "127.0.0.1"),
        hdfs_datanode3_host=os.getenv("HDFS_DATANODE3_HOST", "datanode3" if internal else "127.0.0.1"),
        hdfs_client_mode=client_mode,
        hdfs_safe_mode_wait_seconds=int(os.getenv("HDFS_SAFE_MODE_WAIT_SECONDS", "300")),
        hdfs_safe_mode_poll_seconds=float(os.getenv("HDFS_SAFE_MODE_POLL_SECONDS", "2")),
        hdfs_retry_attempts=int(os.getenv("HDFS_RETRY_ATTEMPTS", "4")),
        hdfs_retry_backoff_seconds=float(os.getenv("HDFS_RETRY_BACKOFF_SECONDS", "0.5")),
        hdfs_max_datanodes=int(os.getenv("HDFS_MAX_DATANODES", "4")),
        hdfs_replication_factor=int(os.getenv("HDFS_REPLICATION_FACTOR", "2")),
        docker_manager_url=os.getenv("DOCKER_MANAGER_URL", "http://127.0.0.1:19090").rstrip("/"),
        docker_manager_token=os.getenv("DOCKER_MANAGER_TOKEN", ""),
        docker_manager_timeout=float(os.getenv("DOCKER_MANAGER_TIMEOUT", "5")),
        cluster_operation_timeout_seconds=int(os.getenv("HDFS_CLUSTER_OPERATION_TIMEOUT", "180")),
        cluster_operation_poll_seconds=float(os.getenv("HDFS_CLUSTER_OPERATION_POLL", "2")),
        cluster_operation_lock_seconds=int(os.getenv("HDFS_CLUSTER_OPERATION_LOCK_SECONDS", "360")),
        auth_jwt_secret=os.getenv("AUTH_JWT_SECRET", ""),
        auth_token_expire_minutes=int(os.getenv("AUTH_TOKEN_EXPIRE_MINUTES", "30")),
        expected_datanodes=int(os.getenv("HDFS_EXPECTED_DATANODES", "2")),
    )
