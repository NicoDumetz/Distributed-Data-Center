# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : webhdfs.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Saturday December 05 2026
#
# ===========================================================================

from datetime import datetime, timezone
import json
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen
from backend.core.errors import ServiceUnavailable
from backend.core.config import Settings, loadSettings


class HdfsFileNotFound(Exception):
    pass


class WebHdfsRedirect(Exception):
    def __init__(self, location: str) -> None:
        self.location = location


class NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


class WebHdfsStorage:
    def __init__(self, settings: Settings | None = None) -> None:
        settings = settings or loadSettings()
        self.base_url = settings.hdfs_webhdfs_url
        self.user = settings.hdfs_webhdfs_user
        self.timeout = settings.hdfs_webhdfs_timeout
        configured_nodes = {1: (settings.hdfs_datanode1_host, settings.hdfs_datanode1_port), 2: (settings.hdfs_datanode2_host, settings.hdfs_datanode2_port), 3: (settings.hdfs_datanode3_host, settings.hdfs_datanode3_port)}
        self.data_nodes = {f"datanode{number}": configured_nodes.get(number, (f"datanode{number}" if settings.hdfs_client_mode == "compose" else "127.0.0.1", 9864 if settings.hdfs_client_mode == "compose" else 19863 + number)) for number in range(1, settings.hdfs_max_datanodes + 1)}
        self.client_mode = settings.hdfs_client_mode
        self.safe_mode_wait_seconds = settings.hdfs_safe_mode_wait_seconds
        self.safe_mode_poll_seconds = settings.hdfs_safe_mode_poll_seconds
        self.opener = build_opener(NoRedirectHandler())

    def health(self) -> None:
        self._request("GET", "/", {"op": "GETHOMEDIRECTORY"})

    def isSafeMode(self) -> bool:
        try:
            info = self._jmxBean("Hadoop:service=NameNode,name=NameNodeInfo")
            state = info.get("Safemode")
            if not isinstance(state, str):
                raise ValueError("NameNode omitted Safemode")
        except (OSError, URLError, ValueError, TypeError) as error:
            raise ServiceUnavailable("Could not determine NameNode safe-mode state") from error
        normalized = state.strip().lower()
        if normalized in {"", "off", "safe mode is off"}:
            return False
        return True

    def waitForSafeModeExit(self, timeout_seconds: int | None = None) -> None:
        timeout = self.safe_mode_wait_seconds if timeout_seconds is None else timeout_seconds
        deadline = time.monotonic() + timeout
        last_error = None
        while True:
            try:
                if not self.isSafeMode():
                    return
            except ServiceUnavailable as error:
                last_error = error
            if time.monotonic() >= deadline:
                if last_error:
                    raise ServiceUnavailable(f"Could not determine NameNode safe-mode state within {timeout} seconds") from last_error
                raise ServiceUnavailable(f"NameNode remained in safe mode for {timeout} seconds")
            time.sleep(min(self.safe_mode_poll_seconds, max(0, deadline - time.monotonic())))

    def liveDataNodeCount(self) -> int:
        try:
            live_count = self._jmxBean("Hadoop:service=NameNode,name=FSNamesystemState").get("NumLiveDataNodes")
            if not isinstance(live_count, int) or live_count < 0:
                raise ValueError("NameNode JMX omitted NumLiveDataNodes")
            return live_count
        except (OSError, URLError, ValueError, TypeError) as error:
            raise ServiceUnavailable("Could not read live DataNode count from NameNode JMX") from error

    def listDataNodes(self) -> dict[str, dict[str, object]]:
        try:
            info = self._jmxBean("Hadoop:service=NameNode,name=NameNodeInfo")
            live_nodes = json.loads(info["LiveNodes"])
            if not isinstance(live_nodes, dict):
                raise ValueError("NameNode JMX omitted LiveNodes")
            dead_nodes = json.loads(info.get("DeadNodes", "{}"))
            decommissioned_nodes = json.loads(info.get("DecomNodes", "{}"))
            result = {name: {**node, "available": True} for name, node in live_nodes.items()}
            result.update({name: {**node, "available": False, "adminState": "Dead"} for name, node in dead_nodes.items()})
            result.update({name: {**node, "available": name in live_nodes, "adminState": node.get("adminState", "Decommissioned")} for name, node in decommissioned_nodes.items()})
            return result
        except (OSError, URLError, ValueError, TypeError, KeyError) as error:
            raise ServiceUnavailable("Could not read DataNodes from NameNode JMX") from error

    def nameNodeMetrics(self) -> dict[str, object]:
        state = self._jmxBean("Hadoop:service=NameNode,name=FSNamesystemState")
        info = self._jmxBean("Hadoop:service=NameNode,name=NameNodeInfo")
        values = {
            "capacity_total_bytes": self._optionalInt(state.get("CapacityTotal")),
            "capacity_used_bytes": self._optionalInt(state.get("CapacityUsed")),
            "capacity_remaining_bytes": self._optionalInt(state.get("CapacityRemaining")),
            "live_datanodes": self._optionalInt(state.get("NumLiveDataNodes")),
            "dead_datanodes": self._optionalInt(state.get("NumDeadDataNodes")),
            "under_replicated_blocks": self._optionalInt(state.get("UnderReplicatedBlocks")),
            "missing_blocks": self._optionalInt(info.get("NumberOfMissingBlocks")),
            "pending_replication_blocks": self._optionalInt(state.get("PendingReplicationBlocks")),
            "total_blocks": self._optionalInt(info.get("TotalBlocks")),
            "safe_mode": str(info.get("Safemode", "")),
        }
        values["status"] = "ok" if all(value is not None for key, value in values.items() if key != "safe_mode") else "partial"
        values["observed_at"] = datetime.now(timezone.utc)
        return values

    def dataNodeMetrics(self, node_name: str) -> dict[str, object]:
        hostname = node_name.split(":", 1)[0]
        target = self.data_nodes.get(hostname)
        if target is None:
            return {"status": "unavailable", "observed_at": None}
        host, port = target
        try:
            with urlopen(f"http://{host}:{port}/jmx", timeout=self.timeout) as response:
                beans = json.loads(response.read()).get("beans", [])
            datasets = [bean for bean in beans if bean.get("name", "").startswith("Hadoop:service=DataNode,name=FSDatasetState-")]
            if not datasets:
                datasets = [bean for bean in beans if bean.get("name") == "Hadoop:service=DataNode,name=FSDatasetState"]
            if not datasets:
                return {"status": "unavailable", "observed_at": datetime.now(timezone.utc)}
            values = {key: sum(self._optionalInt(bean.get(source)) for bean in datasets) if all(self._optionalInt(bean.get(source)) is not None for bean in datasets) else None for key, source in {"capacity_bytes": "Capacity", "used_bytes": "DfsUsed", "remaining_bytes": "Remaining"}.items()}
            values.update({"status": "ok" if all(value is not None for value in values.values()) else "partial", "observed_at": datetime.now(timezone.utc)})
            return values
        except (OSError, URLError, ValueError, TypeError) as error:
            return {"status": "unavailable", "observed_at": datetime.now(timezone.utc), "error_type": type(error).__name__}

    def _jmxBean(self, query: str) -> dict[str, object]:
        encoded = urlencode({"qry": query})
        with urlopen(f"{self.base_url}/jmx?{encoded}", timeout=self.timeout) as response:
            beans = json.loads(response.read()).get("beans", [])
        if not beans:
            raise ValueError(f"NameNode JMX did not return {query}")
        return beans[0]

    def _optionalInt(self, value: object) -> int | None:
        try:
            return int(value) if value is not None else None
        except (TypeError, ValueError):
            return None

    def listFiles(self, root: str) -> set[str]:
        return set(self.listFilesWithStatus(root))

    def listFilesWithStatus(self, root: str) -> dict[str, dict[str, object]]:
        pending = [root]
        inventory: dict[str, dict[str, object]] = {}
        while pending:
            path = pending.pop()
            try:
                payload = json.loads(self._request("GET", path, {"op": "LISTSTATUS"}))
            except HdfsFileNotFound:
                continue
            statuses = payload.get("FileStatuses", payload.get("FileStatus", {})).get("FileStatus", [])
            for item in statuses:
                child = f"{path.rstrip('/')}/{item['pathSuffix']}"
                if item.get("type") == "DIRECTORY":
                    pending.append(child)
                else:
                    inventory[child] = {"length": int(item.get("length", 0)), "modification_time": item.get("modificationTime")}
        return inventory

    def clusterIdentity(self) -> tuple[str | None, str | None]:
        info = self._jmxBean("Hadoop:service=NameNode,name=NameNodeInfo")
        return info.get("ClusterId"), info.get("BlockPoolId")

    def readDataNodeSnapshot(self, *, include_metrics: bool = True) -> tuple[datetime, list[dict[str, object]]]:
        timestamp = datetime.now(timezone.utc)
        live_nodes = self.listDataNodes()
        nodes = []
        for name, node in sorted(live_nodes.items()):
            state = str(node.get("adminState", "In Service" if node.get("available") else "Dead"))
            address = str(node.get("xferaddr", node.get("infoAddr", name)))
            metrics = self.dataNodeMetrics(name) if include_metrics and node.get("available") else {"status": "unavailable", "observed_at": None}
            nodes.append({"name": name, "address": address, "state": state, "available": bool(node.get("available")), "block_count": self._optionalInt(node.get("numBlocks")), "last_heartbeat_seconds": self._optionalInt(node.get("lastContact")), "last_block_report": str(node.get("lastBlockReport")) if node.get("lastBlockReport") is not None else None, "hadoop_metrics": metrics, "hadoop_metrics_status": metrics["status"]})
        return timestamp, nodes

    def put(self, path: str, content: bytes) -> None:
        url = self._url(path, {"op": "CREATE", "overwrite": "true"})
        redirect = self._redirect("PUT", url)
        self._send("PUT", self._localDataNodeUrl(redirect), content)

    def mkdirs(self, path: str) -> None:
        self._request("PUT", path, {"op": "MKDIRS"})

    def read(self, path: str) -> bytes:
        url = self._url(path, {"op": "OPEN"})
        redirect = self._redirect("GET", url)
        return self._send("GET", self._localDataNodeUrl(redirect))

    def readIfExists(self, path: str) -> bytes | None:
        try:
            return self.read(path)
        except HdfsFileNotFound:
            return None

    def exists(self, path: str) -> bool:
        try:
            self._request("GET", path, {"op": "GETFILESTATUS"})
            return True
        except HdfsFileNotFound:
            return False

    def fileLength(self, path: str) -> int:
        payload = json.loads(self._request("GET", path, {"op": "GETFILESTATUS"}))
        return int(payload["FileStatus"]["length"])

    def fileChecksum(self, path: str) -> dict[str, str]:
        try:
            response = self._request("GET", path, {"op": "GETFILECHECKSUM"})
        except WebHdfsRedirect as redirect:
            target = self._localDataNodeUrl(self._validatedDataNodeRedirect(redirect.location))
            try:
                response = self._send("GET", target)
            except WebHdfsRedirect as error:
                raise ServiceUnavailable("DataNode returned an unexpected WebHDFS redirect") from error
        payload = json.loads(response)["FileChecksum"]
        algorithm, checksum = payload.get("algorithm"), payload.get("bytes")
        if not isinstance(algorithm, str) or not isinstance(checksum, str):
            raise ServiceUnavailable("NameNode omitted the HDFS file checksum metadata")
        return {"algorithm": algorithm, "bytes": checksum}

    def delete(self, path: str) -> None:
        try:
            self._request("DELETE", path, {"op": "DELETE", "recursive": "false"})
        except HdfsFileNotFound:
            return

    def _request(self, method: str, path: str, params: dict[str, str]) -> bytes:
        return self._send(method, self._url(path, params))

    def _url(self, path: str, params: dict[str, str]) -> str:
        query = urlencode({**params, "user.name": self.user})
        return f"{self.base_url}/webhdfs/v1/{quote(path.lstrip('/'), safe='/')}?{query}"

    def _redirect(self, method: str, url: str) -> str:
        try:
            self.opener.open(Request(url, method=method), timeout=self.timeout)
        except WebHdfsRedirect as redirect:
            return self._validatedDataNodeRedirect(redirect.location)
        except HTTPError as error:
            if error.code == 404:
                raise HdfsFileNotFound("HDFS file does not exist") from error
            if error.code in (307, 308) and error.headers.get("Location"):
                return self._validatedDataNodeRedirect(error.headers["Location"])
            raise ServiceUnavailable(f"WebHDFS returned HTTP {error.code}") from error
        except (OSError, URLError, ValueError) as error:
            raise ServiceUnavailable("WebHDFS is unavailable") from error
        raise ServiceUnavailable("WebHDFS did not return a DataNode redirect")

    def _validatedDataNodeRedirect(self, url: str) -> str:
        try:
            parts = urlsplit(url)
            valid = parts.scheme == "http" and parts.hostname in self.data_nodes and parts.port == 9864 and not parts.username and not parts.password and not parts.fragment and parts.path.startswith("/webhdfs/v1/")
        except ValueError:
            valid = False
        if not valid:
            raise ServiceUnavailable("NameNode returned a redirect to an unexpected DataNode")
        return url

    def _send(self, method: str, url: str, body: bytes | None = None) -> bytes:
        try:
            headers = {"Content-Type": "application/octet-stream"} if body is not None else {}
            with self.opener.open(Request(url, data=body, headers=headers, method=method), timeout=self.timeout) as response:
                return response.read()
        except HTTPError as error:
            if error.code == 404:
                raise HdfsFileNotFound("HDFS file does not exist") from error
            if error.code in (307, 308) and error.headers.get("Location"):
                raise WebHdfsRedirect(error.headers["Location"]) from error
            raise ServiceUnavailable(f"WebHDFS returned HTTP {error.code}") from error
        except (OSError, URLError, ValueError) as error:
            raise ServiceUnavailable("WebHDFS is unavailable") from error

    def _localDataNodeUrl(self, url: str) -> str:
        parts = urlsplit(url)
        hostname = parts.hostname or ""
        if hostname in self.data_nodes:
            host, port = self.data_nodes[hostname]
            netloc = f"{host}:{port}"
            return urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))
        if self.client_mode == "host" and hostname.lower() in {"localhost", "::1"}:
            return urlunsplit((parts.scheme, f"127.0.0.1:{parts.port}" if parts.port else "127.0.0.1", parts.path, parts.query, parts.fragment))
        return url
