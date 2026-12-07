# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : test_webhdfs.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Monday December 07 2026
#
# ===========================================================================

from dataclasses import replace
import pytest
from backend.core.config import loadSettings
from backend.core.errors import ServiceUnavailable
from backend.storage.webhdfs import WebHdfsStorage


def testDataNodeRedirectUsesHostOrComposeAddressAndIPv4Localhost():
    settings = loadSettings()
    host = WebHdfsStorage(replace(settings, hdfs_client_mode="host", hdfs_datanode1_host="127.0.0.1", hdfs_datanode1_port=19864))
    compose = WebHdfsStorage(replace(settings, hdfs_client_mode="compose", hdfs_datanode1_host="datanode1", hdfs_datanode1_port=9864))
    assert host._localDataNodeUrl("http://datanode1:9864/webhdfs") == "http://127.0.0.1:19864/webhdfs"
    assert host._localDataNodeUrl("http://localhost:9864/webhdfs") == "http://127.0.0.1:9864/webhdfs"
    assert host._localDataNodeUrl("http://[::1]:9864/webhdfs") == "http://127.0.0.1:9864/webhdfs"
    assert compose._localDataNodeUrl("http://datanode1:9864/webhdfs") == "http://datanode1:9864/webhdfs"
    assert compose._localDataNodeUrl("http://localhost:9864/webhdfs") == "http://localhost:9864/webhdfs"


def testSafeModeWaitExitsAndTimesOut(monkeypatch):
    storage = WebHdfsStorage(replace(loadSettings(), hdfs_safe_mode_poll_seconds=0.001))
    states = iter((True, False))
    monkeypatch.setattr(storage, "isSafeMode", lambda: next(states))
    monkeypatch.setattr("backend.storage.webhdfs.time.sleep", lambda _seconds: None)
    storage.waitForSafeModeExit(timeout_seconds=1)
    monkeypatch.setattr(storage, "isSafeMode", lambda: True)
    with pytest.raises(ServiceUnavailable, match="remained in safe mode"):
        storage.waitForSafeModeExit(timeout_seconds=0)
    monkeypatch.setattr(storage, "isSafeMode", lambda: (_ for _ in ()).throw(ServiceUnavailable("NameNode unavailable")))
    with pytest.raises(ServiceUnavailable, match="Could not determine"):
        storage.waitForSafeModeExit(timeout_seconds=0)
