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

import json
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen
from backend.core.errors import ServiceUnavailable
from backend.core.config import Settings, loadSettings


class HdfsFileNotFound(Exception):
    pass


class NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


class WebHdfsStorage:
    def __init__(self, settings: Settings | None = None) -> None:
        settings = settings or loadSettings()
        self.base_url = settings.hdfs_webhdfs_url
        self.user = settings.hdfs_webhdfs_user
        self.timeout = settings.hdfs_webhdfs_timeout
        self.data_nodes = {
            "datanode1": ("localhost", settings.hdfs_datanode1_port),
            "datanode2": ("localhost", settings.hdfs_datanode2_port),
        }
        self.opener = build_opener(NoRedirectHandler())

    def health(self) -> None:
        self._request("GET", "/", {"op": "GETHOMEDIRECTORY"})

    def liveDataNodeCount(self) -> int:
        jmx_query = urlencode({"qry": "Hadoop:service=NameNode,name=FSNamesystemState"})
        try:
            with urlopen(f"{self.base_url}/jmx?{jmx_query}", timeout=self.timeout) as response:
                beans = json.loads(response.read()).get("beans", [])
            live_count = beans[0].get("NumLiveDataNodes") if beans else None
            if not isinstance(live_count, int) or live_count < 0:
                raise ValueError("NameNode JMX omitted NumLiveDataNodes")
            return live_count
        except (OSError, URLError, ValueError, TypeError) as error:
            raise ServiceUnavailable("Could not read live DataNode count from NameNode JMX") from error

    def put(self, path: str, content: bytes) -> None:
        url = self._url(path, {"op": "CREATE", "overwrite": "true"})
        redirect = self._redirect("PUT", url)
        self._send("PUT", self._localDataNodeUrl(redirect), content)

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
        except HTTPError as error:
            if error.code == 404:
                raise HdfsFileNotFound("HDFS file does not exist") from error
            if error.code in (307, 308) and error.headers.get("Location"):
                return error.headers["Location"]
            raise ServiceUnavailable(f"WebHDFS returned HTTP {error.code}") from error
        except (OSError, URLError, ValueError) as error:
            raise ServiceUnavailable("WebHDFS is unavailable") from error
        raise ServiceUnavailable("WebHDFS did not return a DataNode redirect")

    def _send(self, method: str, url: str, body: bytes | None = None) -> bytes:
        try:
            headers = {"Content-Type": "application/octet-stream"} if body is not None else {}
            with self.opener.open(Request(url, data=body, headers=headers, method=method), timeout=self.timeout) as response:
                return response.read()
        except HTTPError as error:
            if error.code == 404:
                raise HdfsFileNotFound("HDFS file does not exist") from error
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
        return url
