Distributed Data Center
This project builds a small distributed data center for managing users, articles and reading activity.

We will use two MySQL databases to store the relational data and apply the data placement rules from the project brief. Hadoop HDFS will store article text, images and videos. A FastAPI backend will coordinate requests between the databases and HDFS. The user interface will be built with React and TypeScript.

The project will support data loading, distributed queries, the generation of Be-Read and Popular-Rank data, and basic monitoring of the databases and stored data.

We will focus first on the required features and use the 10 GB generated dataset. Advanced features such as standby servers and data migration are outside the initial scope.

## Local development

Copy `.env.example` to `.env`, then start the two MySQL instances:

```bash
cp .env.example .env
docker compose --env-file .env -f infra/compose.yaml up -d
```

This starts MySQL DBMS1 and DBMS2, plus the local HDFS NameNode and two DataNodes. To start HDFS alone, run:

```bash
docker compose --env-file .env -f infra/compose.yaml up -d namenode datanode1 datanode2
```

The HDFS image is the Apache-published `ghcr.io/apache/hadoop:3.4.3` for all three nodes. Using one pinned upstream version keeps their Hadoop protocols compatible and avoids relying on older third-party images. The NameNode UI and WebHDFS are available at <http://localhost:9870>; the NameNode RPC port is `8020`. HDFS metadata and each DataNode's blocks persist in separate Docker volumes. WebHDFS is enabled with a replication factor of two for the two DataNodes.

From the repository root, install and run the FastAPI backend:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
uvicorn backend.main:app --reload
```

If your terminal is already in `backend/`, use these paths instead:

```bash
python -m pip install -r requirements.txt
python -m uvicorn main:app --reload
```

The API health endpoints are <http://127.0.0.1:8000/health> and <http://127.0.0.1:8000/health/hdfs>. The HDFS check calls WebHDFS `GETHOMEDIRECTORY` and returns HTTP `503` while HDFS is unavailable. `HDFS_WEBHDFS_URL`, `HDFS_WEBHDFS_USER`, and `HDFS_WEBHDFS_TIMEOUT` in `.env` configure that check. MySQL DBMS1 is exposed on port `3306` and DBMS2 on port `3307`. Database connections are not wired into the API yet.

### Development launcher

From the repository root, `./dev.sh` starts both databases, HDFS, the backend, and the frontend. The first run creates the backend virtual environment and installs its dependencies; it also installs frontend packages if `front/node_modules` does not exist. Press `Ctrl+C` to stop all services started in this mode.

To start one part only, pass its name:

```bash
./dev.sh db
./dev.sh hdfs
./dev.sh backend
./dev.sh front
./dev.sh status
./dev.sh stop
```

`status` shows the container status. Before starting Docker services, the launcher checks their published ports and stops with a message if a port is already occupied. `stop` stops the full stack if it was started with `./dev.sh`; otherwise, it stops the containers. It preserves their data volumes. Use `./dev.sh --help` to show the available options. When running an individual foreground mode (`backend` or `front`), press `Ctrl+C` in that terminal to stop it.
