# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : test_docker_manager.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

from pathlib import Path
from types import SimpleNamespace
import pytest
from fastapi import HTTPException
from docker_manager import docker_service, schemas, security


def testManagerRequiresLongTokenAndAllowlistedNodes(monkeypatch):
    monkeypatch.setenv("DOCKER_MANAGER_TOKEN", "synthetic-manager-token-value-0123456789")
    monkeypatch.setenv("HDFS_MAX_DATANODES", "6")
    with pytest.raises(HTTPException) as unauthenticated:
        security.authenticate(None)
    assert unauthenticated.value.status_code == 401
    assert security.nodeNumber("datanode4") == 4
    with pytest.raises(HTTPException):
        security.nodeNumber("namenode")
    with pytest.raises(HTTPException):
        security.nodeNumber("datanode8;rm")


def testManagerOperationLockPreventsConcurrentClusterChanges(monkeypatch):
    token = "synthetic-manager-token-value-0123456789"
    monkeypatch.setenv("DOCKER_MANAGER_TOKEN", token)
    security._active_operation = None
    payload = schemas.OperationRequest(operation_id="1" * 32)
    assert security.acquireOperation(payload, token)["status"] == "locked"
    with pytest.raises(HTTPException) as concurrent:
        security.acquireOperation(schemas.OperationRequest(operation_id="2" * 32), token)
    assert concurrent.value.status_code == 409
    with pytest.raises(HTTPException):
        security.requireOperation("2" * 32)
    assert security.releaseOperation(payload, token)["status"] == "released"


def testManagerUpdatesOnlyTargetExclusionAndConfirmsHadoop(monkeypatch, tmp_path: Path):
    config = tmp_path / "dfs.exclude"
    config.write_text("# retained comment\ndatanode5\n", encoding="utf-8")
    manager_obj = SimpleNamespace(attrs={"Mounts": [{"Destination": str(config), "Source": str(config)}]})
    namenode = SimpleNamespace(exec_run=lambda *_args, **_kwargs: SimpleNamespace(exit_code=0))
    fake_client = SimpleNamespace()
    monkeypatch.setattr(docker_service, "managerContainer", lambda _client: manager_obj)
    monkeypatch.setattr(docker_service, "nameNode", lambda _client: namenode)
    monkeypatch.setattr(docker_service, "mountedFile", lambda _manager, _destination: config)
    monkeypatch.setenv("HDFS_MAX_DATANODES", "6")
    result = docker_service.setExcluded(fake_client, "datanode4", True)
    assert result["refreshed"] is True
    assert config.read_text(encoding="utf-8") == "# retained comment\ndatanode5\ndatanode4\n"
    docker_service.setExcluded(fake_client, "datanode5", False)
    assert config.read_text(encoding="utf-8") == "# retained comment\ndatanode4\n"


def testManagerReadsDecommissionedNodesFromNameNodeJmx(monkeypatch):
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            import json

            return json.dumps({"beans": [{"DecomNodes": json.dumps({"datanode3:9866": {}})}]}).encode()

    monkeypatch.setattr(docker_service, "urlopen", lambda *_args, **_kwargs: Response())
    assert docker_service.decommissionedNodes() == {"datanode3:9866"}
