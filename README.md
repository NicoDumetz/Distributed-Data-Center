Distributed Data Center
This project builds a small distributed data center for managing users, articles and reading activity.

We will use two MySQL databases to store the relational data and apply the data placement rules from the project brief. Hadoop HDFS will store article text, images and videos. A FastAPI backend will coordinate requests between the databases and HDFS. The user interface will be built with React and TypeScript.

The project will support data loading, distributed queries, the generation of Be-Read and Popular-Rank data, and basic monitoring of the databases and stored data.

We will focus first on the required features and use the 10 GB generated dataset. Advanced features such as standby servers and data migration are outside the initial scope.

## Local development

Copy `.env.example` to `.env`, then start the two MySQL instances:

```bash
cp .env.example .env
docker compose -f infra/compose.yaml up -d
```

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

The API health endpoint is available at <http://127.0.0.1:8000/health>. MySQL DBMS1 is exposed on port `3306` and DBMS2 on port `3307`. The databases use separate persistent Docker volumes. Database connections are not wired into the API yet.
