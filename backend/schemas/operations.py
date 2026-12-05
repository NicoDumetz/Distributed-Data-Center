# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : operations.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================


from __future__ import annotations
from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field


class ArchiveInstanceResult(BaseModel):
    sop_instance_uid: str
    result: str = Field(description="imported, duplicate_ignored, or failed")
    reason: str | None = None


class StudyArchiveImportResponse(BaseModel):
    study_instance_uid: str
    series_count: int
    imported_count: int
    duplicate_count: int
    failed_count: int
    instances: list[ArchiveInstanceResult]


class RetryInstanceResponse(BaseModel):
    sop_instance_uid: str
    result: str
    storage_state: str


class ReconcileRequest(BaseModel):
    dry_run: bool = True
    delete_orphan_ids: list[str] = Field(default_factory=list, max_length=1000, description="Opaque orphan IDs copied from a dry-run report; only these files can be deleted")


class ReconcileIssue(BaseModel):
    sop_instance_uid: str | None = None
    object_id: str | None = None
    issue: str
    action: str


class ReconcileResponse(BaseModel):
    dry_run: bool
    checked_at: datetime
    issue_count: int
    issues: list[ReconcileIssue]


class DataNodeInfo(BaseModel):
    name: str
    address: str
    state: str
    available: bool | None
    block_count: int | None
    last_heartbeat_seconds: float | None = None
    last_block_report: str | None = None
    hadoop_metrics: dict[str, Any] | None = None
    hadoop_metrics_status: str = "unavailable"
    docker: "ContainerObservation | None" = None


class DataNodeListResponse(BaseModel):
    refreshed_at: datetime
    nodes: list[DataNodeInfo]
    replication_factor: int | None = None
    missing_blocks: int | None = None
    under_replicated_blocks: int | None = None


class ContainerObservation(BaseModel):
    service_id: str | None = None
    status: str
    source: str = "Docker Engine"
    observed_at: datetime | None = None
    container_id: str | None = None
    hostname: str | None = None
    state: str | None = None
    health: str | None = None
    restart_count: int | None = None
    cpu_percent: float | None = None
    memory_usage_bytes: int | None = None
    memory_limit_bytes: int | None = None


class ServiceObservation(BaseModel):
    status: str
    source: str
    observed_at: datetime | None = None
    details: dict[str, int | float | str | bool | None] = Field(default_factory=dict)


class InfrastructureService(BaseModel):
    service_id: str
    role: str
    hostname: str | None = None
    health: ServiceObservation
    container: ContainerObservation
    metrics: ServiceObservation


class ClusterOverviewResponse(BaseModel):
    status: str
    collected_at: datetime
    services: list[InfrastructureService]


class ClusterOperationResponse(BaseModel):
    operation_id: str
    operation: str
    node_id: str
    status: Literal["queued", "running", "completed", "refused", "failed"]
    progress: str
    started_at: datetime
    updated_at: datetime
    result: dict[str, str | int | bool | None] | None = None
    error: str | None = None
