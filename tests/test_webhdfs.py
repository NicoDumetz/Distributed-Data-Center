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
from io import BytesIO
from urllib.error import HTTPError
import pytest
from backend.core.config import loadSettings
from backend.core.errors import ServiceUnavailable
from backend.storage.webhdfs import WebHdfsRedirect, WebHdfsStorage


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


def testFileChecksumFollowsOnlyValidatedNameNodeRedirect():
    settings = replace(loadSettings(), hdfs_client_mode="host", hdfs_datanode1_host="127.0.0.1", hdfs_datanode1_port=19864)
    storage = WebHdfsStorage(settings)
    requested_urls = []

    class FakeOpener:
        def open(self, request, timeout):
            requested_urls.append(request.full_url)
            if len(requested_urls) == 1:
                raise HTTPError(request.full_url, 307, "Temporary Redirect", {"Location": "http://datanode1:9864/webhdfs/v1/pacs/test.dcm?op=GETFILECHECKSUM"}, None)
            return BytesIO(b'{"FileChecksum":{"algorithm":"MD5-of-1MD5-of-512CRC32C","bytes":"abc="}}')

    storage.opener = FakeOpener()
    assert storage.fileChecksum("/pacs/test.dcm") == {"algorithm": "MD5-of-1MD5-of-512CRC32C", "bytes": "abc="}
    assert len(requested_urls) == 2
    assert "127.0.0.1:19864/webhdfs/v1/pacs/test.dcm" in requested_urls[1]


def testFileChecksumRejectsUnexpectedRedirectHostBeforeContact(monkeypatch):
    settings = replace(loadSettings(), hdfs_client_mode="host", hdfs_datanode1_host="127.0.0.1", hdfs_datanode1_port=19864)
    storage = WebHdfsStorage(settings)
    monkeypatch.setattr(storage, "_request", lambda *_args: (_ for _ in ()).throw(WebHdfsRedirect("http://attacker.invalid:9864/webhdfs/v1/pacs/test.dcm")))
    contacted = []
    monkeypatch.setattr(storage, "_send", lambda *args: contacted.append(args))
    with pytest.raises(ServiceUnavailable, match="unexpected DataNode"):
        storage.fileChecksum("/pacs/test.dcm")
    assert contacted == []


@pytest.mark.integration
def testFileChecksumAgainstLocalHdfsWhenEnabled():
    import os

    path = os.getenv("HDFS_CHECKSUM_TEST_PATH")
    if not path:
        pytest.skip("Set HDFS_CHECKSUM_TEST_PATH to an existing small HDFS fixture")
    storage = WebHdfsStorage()
    assert storage.fileChecksum(path)["algorithm"].startswith("MD5-of-")
