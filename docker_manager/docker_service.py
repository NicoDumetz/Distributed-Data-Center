# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : docker_service.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import threading
from typing import Any
from urllib.parse import urlencode
from urllib.request import urlopen
from fastapi import HTTPException
from docker_manager.config import HADOOP_IMAGE, NODE_PATTERN
from docker_manager.security import nodeNumber

_file_lock = threading.Lock()


def managerClient():
    import docker

    return docker.from_env()


def managerContainer(client):
    try:
        return client.containers.get(os.getenv("HOSTNAME", ""))
    except Exception as error:
        raise HTTPException(status_code=503, detail="Docker manager container identity is unavailable") from error


def projectName(client) -> str:
    labels = managerContainer(client).labels
    return labels.get("com.docker.compose.project", "infra")


def projectContainers(client) -> list[Any]:
    project = projectName(client)
    compose = client.containers.list(all=True, filters={"label": f"com.docker.compose.project={project}"})
    managed = client.containers.list(all=True, filters={"label": "mini-pacs.cluster=true"})
    return list({item.id: item for item in compose + managed}.values())


def nodeIdentifier(container) -> str:
    return container.labels.get("mini-pacs.datanode") or container.labels.get("com.docker.compose.service", "")


def serviceIdentifier(container) -> str:
    return nodeIdentifier(container) or "unknown"


def namedNodes(client) -> dict[str, Any]:
    return {identifier: item for item in projectContainers(client) if NODE_PATTERN.fullmatch(identifier := nodeIdentifier(item))}


def nameNode(client):
    project = projectName(client)
    found = [item for item in client.containers.list(all=True, filters={"label": f"com.docker.compose.project={project}"}) if item.labels.get("com.docker.compose.service") == "namenode"]
    if not found:
        raise HTTPException(status_code=503, detail="NameNode container is unavailable")
    return found[0]


def networkFor(client, namenode) -> Any:
    networks = list(namenode.attrs.get("NetworkSettings", {}).get("Networks", {}))
    if not networks:
        raise HTTPException(status_code=503, detail="Compose network is unavailable")
    return client.networks.get(networks[0])


def hostMount(manager, destination: str) -> str:
    for mount in manager.attrs.get("Mounts", []):
        if mount.get("Destination") == destination:
            return str(mount["Source"])
    raise HTTPException(status_code=503, detail="Manager configuration mount is unavailable")


def mountedFile(manager, destination: str) -> Path:
    if any(mount.get("Destination") == destination for mount in manager.attrs.get("Mounts", [])):
        path = Path(destination)
        if path.is_file():
            return path
    raise HTTPException(status_code=503, detail="Manager configuration file is unavailable")


def ensureNode(client, number: int):
    node_id = f"datanode{number}"
    existing = namedNodes(client)
    if node_id in existing:
        container = existing[node_id]
        container.reload()
        if container.status != "running":
            container.start()
        return container
    if number < 3:
        raise HTTPException(status_code=409, detail="The two base DataNodes are managed by Compose")
    manager = managerContainer(client)
    namenode = nameNode(client)
    network = networkFor(client, namenode)
    core = hostMount(manager, "/manager/hadoop/core-site.xml")
    hdfs = hostMount(manager, "/manager/hadoop/hdfs-site.xml")
    volume_name = f"{projectName(client)}_{node_id}_data"
    try:
        volume = client.volumes.get(volume_name)
    except Exception:
        volume = client.volumes.create(name=volume_name, labels={"mini-pacs.cluster": "true", "mini-pacs.datanode": node_id})
    container = client.containers.create(
        image=HADOOP_IMAGE,
        name=f"mini-pacs-{projectName(client)}-{node_id}",
        hostname=node_id,
        command=["hdfs", "datanode"],
        environment={"HDFS_DATANODE_USER": "hadoop", "HADOOP_CONF_DIR": "/opt/hadoop/etc/hadoop", "HADOOP_OPTS": f"-Ddfs.datanode.hostname={node_id}"},
        volumes={volume.name: {"bind": "/tmp", "mode": "rw"}, core: {"bind": "/opt/hadoop/etc/hadoop/core-site.xml", "mode": "ro"}, hdfs: {"bind": "/opt/hadoop/etc/hadoop/hdfs-site.xml", "mode": "ro"}},
        ports={"9864/tcp": ("127.0.0.1", 19863 + number)},
        labels={"mini-pacs.cluster": "true", "mini-pacs.datanode": node_id},
        detach=True,
    )
    try:
        network.connect(container, aliases=[node_id])
        container.start()
    except Exception as error:
        raise HTTPException(status_code=503, detail="DataNode container could not start") from error
    return container


def excludedHosts(manager) -> set[str]:
    path = mountedFile(manager, "/manager-config/dfs.exclude")
    return {line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip() and not line.lstrip().startswith("#")}


def setExcluded(client, node_id: str, excluded: bool) -> dict[str, Any]:
    nodeNumber(node_id)
    manager = managerContainer(client)
    path = mountedFile(manager, "/manager-config/dfs.exclude")
    with _file_lock:
        lines = path.read_text(encoding="utf-8").splitlines()
        updated = [line for line in lines if line.strip() != node_id]
        if excluded:
            updated.append(node_id)
        path.write_text("\n".join(updated) + ("\n" if updated else ""), encoding="utf-8")
    result = nameNode(client).exec_run(["hdfs", "dfsadmin", "-refreshNodes"], user="hadoop", demux=True)
    if result.exit_code != 0:
        raise HTTPException(status_code=503, detail="NameNode rejected the node refresh")
    return {"node_id": node_id, "excluded": excluded, "refreshed": True}


def nameNodeStatus(client) -> dict[str, Any]:
    output = nameNode(client).exec_run(["hdfs", "dfsadmin", "-report"], demux=True)
    if output.exit_code != 0:
        raise HTTPException(status_code=503, detail="NameNode status is unavailable")
    return {"report": (output.output[0] or b"").decode("utf-8", "replace")}


def decommissionedNodes() -> set[str]:
    query = urlencode({"qry": "Hadoop:service=NameNode,name=NameNodeInfo"})
    with urlopen(f"http://namenode:9870/jmx?{query}", timeout=5) as response:
        bean = json.loads(response.read())["beans"][0]
    return set(json.loads(bean.get("DecomNodes", "{}")).keys())


def containerObservation(container) -> dict[str, Any]:
    container.reload()
    state = container.attrs.get("State", {})
    health = state.get("Health", {}).get("Status")
    stats = None
    if container.status == "running":
        try:
            stats = container.stats(stream=False)
        except Exception:
            stats = None
    cpu_percent = None
    memory = stats.get("memory_stats", {}) if stats else {}
    if stats:
        cpu = stats.get("cpu_stats", {})
        previous = stats.get("precpu_stats", {})
        cpu_delta = cpu.get("cpu_usage", {}).get("total_usage", 0) - previous.get("cpu_usage", {}).get("total_usage", 0)
        system_delta = cpu.get("system_cpu_usage", 0) - previous.get("system_cpu_usage", 0)
        if system_delta > 0:
            cpu_percent = round(cpu_delta / system_delta * len(cpu.get("cpu_usage", {}).get("percpu_usage", [1])) * 100, 2)
    return {"service_id": serviceIdentifier(container), "status": "observed", "source": "Docker Engine", "observed_at": datetime.now(timezone.utc), "container_id": container.short_id, "hostname": container.name, "state": state.get("Status", container.status), "health": health, "restart_count": container.attrs.get("RestartCount"), "cpu_percent": cpu_percent, "memory_usage_bytes": memory.get("usage") if stats else None, "memory_limit_bytes": memory.get("limit") if stats else None}


def readContainerObservations() -> dict[str, Any]:
    client = managerClient()
    containers = [containerObservation(item) for item in projectContainers(client)]
    return {"observed_at": datetime.now(timezone.utc), "containers": containers}


def readNodeInventory() -> dict[str, Any]:
    client = managerClient()
    manager = managerContainer(client)
    excluded = excludedHosts(manager)
    nodes = {node_id: {"container_id": item.short_id, "state": item.status, "name": item.name, "excluded": node_id in excluded} for node_id, item in namedNodes(client).items()}
    return {"nodes": nodes}


def startDataNode(node_id: str) -> dict[str, str]:
    container = ensureNode(managerClient(), nodeNumber(node_id))
    return {"node_id": node_id, "state": container.status}


def updateNodeExclusion(node_id: str, excluded: bool) -> dict[str, Any]:
    return setExcluded(managerClient(), node_id, excluded)


def stopDataNode(node_id: str) -> dict[str, str]:
    nodeNumber(node_id)
    client = managerClient()
    existing = namedNodes(client).get(node_id)
    if existing is None or node_id not in excludedHosts(managerContainer(client)):
        raise HTTPException(status_code=409, detail="Only excluded, known DataNodes can be stopped")
    report = nameNodeStatus(client)["report"]
    if not any(name.split(":", 1)[0] == node_id for name in decommissionedNodes()):
        raise HTTPException(status_code=409, detail="NameNode has not confirmed DataNode decommission")
    if "Under replicated blocks: 0" not in report or "Missing blocks: 0" not in report:
        raise HTTPException(status_code=409, detail="HDFS has not confirmed safe block replication")
    live_section = re.search(r"Live datanodes \(\d+\):(.*?)(?=\n(?:Dead|Decommissioned|Entering maintenance) datanodes|\Z)", report, re.S)
    active = re.findall(r"^Hostname: ([^\n]+)\nDecommission Status : Normal$", live_section.group(1), re.M) if live_section else []
    if len(active) < int(os.getenv("HDFS_REPLICATION_FACTOR", "2")):
        raise HTTPException(status_code=409, detail="Remaining DataNodes cannot satisfy the configured replication factor")
    existing.stop(timeout=15)
    return {"node_id": node_id, "state": "stopped"}
