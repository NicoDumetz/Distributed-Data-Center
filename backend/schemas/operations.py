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


class DbmsRetireRequest(BaseModel):
    dry_run: bool = Field(default=True, description="Keep true to inspect safety. Set false only after reviewing the simulation.")


class StandbyPromoteRequest(BaseModel):
    confirm: bool = Field(default=False, description="Must be true to permit a controlled primary fence and standby promotion.")


class OrphanRepairRequest(BaseModel):
    path: str = Field(min_length=1, max_length=768, examples=["/articles/article123/image.jpg"])
    confirm: bool = Field(default=False, description="Explicitly authorize deletion of this single path after it is rechecked as unreferenced.")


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
