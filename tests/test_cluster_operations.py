# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : test_cluster_operations.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

from types import SimpleNamespace
from io import BytesIO
from urllib.error import HTTPError, URLError
import pytest
from backend.core.errors import InvalidRequest, ServiceUnavailable
from backend.services import cluster, docker_manager


def resetOperationState(monkeypatch):
    monkeypatch.setattr(cluster, "_busy", False)
    monkeypatch.setattr(cluster._executor, "submit", lambda *_args: None)
    monkeypatch.setattr(cluster.docker_manager, "acquireOperation", lambda _operation_id: None)


def testDecommissionRefusesWhenRemainingNodesCannotMeetReplication(monkeypatch):
    resetOperationState(monkeypatch)
    nodes = {f"datanode{number}": {"available": True, "state": "In Service"} for number in (1, 2)}
    monkeypatch.setattr(cluster, "currentNodes", lambda: (nodes, {}))
    monkeypatch.setattr(cluster, "loadSettings", lambda: SimpleNamespace(hdfs_replication_factor=2, hdfs_max_datanodes=4))
    monkeypatch.setattr(cluster.storage, "nameNodeMetrics", lambda: {"missing_blocks": 0, "under_replicated_blocks": 0})
    with pytest.raises(InvalidRequest, match="cannot currently satisfy"):
        cluster.beginOperation("decommission", "datanode1", 1)
    assert cluster._busy is False


def testRecommissionCanRecoverAnExcludedNodeMissingFromNameNode(monkeypatch):
    resetOperationState(monkeypatch)
    nodes = {}
    managed = {"datanode3": {"excluded": True, "state": "exited"}}
    monkeypatch.setattr(cluster, "currentNodes", lambda: (nodes, managed))
    monkeypatch.setattr(cluster, "loadSettings", lambda: SimpleNamespace(hdfs_replication_factor=2, hdfs_max_datanodes=4))
    operation = cluster.beginOperation("recommission", "datanode3", 7)
    assert operation.status == "queued"
    assert operation.node_id == "datanode3"
    assert cluster._busy is True


def testDockerManagerMapsRefusalAndTransportFailures(monkeypatch):
    monkeypatch.setattr(docker_manager, "loadSettings", lambda: SimpleNamespace(docker_manager_token="x" * 32, docker_manager_url="http://manager", docker_manager_timeout=1))
    refusal = HTTPError("http://manager", 409, "refused", {}, BytesIO(b'{"detail":"replication safety check failed"}'))
    monkeypatch.setattr(docker_manager, "urlopen", lambda *_args, **_kwargs: (_ for _ in ()).throw(refusal))
    with pytest.raises(InvalidRequest, match="replication safety"):
        docker_manager.callManager("/internal/test")

    monkeypatch.setattr(docker_manager, "urlopen", lambda *_args, **_kwargs: (_ for _ in ()).throw(URLError("offline")))
    with pytest.raises(ServiceUnavailable, match="unavailable"):
        docker_manager.callManager("/internal/test")


def testTopologyUsesOnlyNameNodeData(monkeypatch):
    from backend.api.routes import admin

    monkeypatch.setattr(admin.storage, "listDataNodes", lambda: {"datanode1:9866": {"available": True, "numBlocks": 7}})
    monkeypatch.setattr(admin.storage, "nameNodeMetrics", lambda: {"under_replicated_blocks": 2})
    monkeypatch.setattr(admin.storage, "dataNodeMetrics", lambda _: pytest.fail("Unexpected DataNode JMX query"))
    monkeypatch.setattr(admin.docker_manager, "listContainers", lambda: pytest.fail("Unexpected Docker stats query"))
    monkeypatch.setattr(admin, "loadSettings", lambda: SimpleNamespace(hdfs_replication_factor=2))
    topology = admin.listDataNodesRoute(details=False)
    assert topology.nodes[0].block_count == 7
    assert topology.nodes[0].state == "In Service"
    assert topology.under_replicated_blocks == 2
    assert topology.replication_factor == 2
