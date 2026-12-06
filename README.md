# Distributed Data Center

Course project for Distributed Database Systems. The backend uses FastAPI, two MySQL DBMSs for the prescribed fragments, and HDFS for article content. The React frontend is unchanged. Use synthetic or anonymized data only; the unauthenticated catalogue is not intended for production personal data.

## Local development

Run commands from the repository root. Copy `.env.example` to `.env`, then set local secrets (especially `AUTH_JWT_SECRET` and `ADMIN_PASSWORD`). Do not commit `.env`.

```bash
cp .env.example .env
python -m venv backend/.venv
source backend/.venv/bin/activate
python -m pip install -r backend/requirements.txt
./dev.sh all
python -m alembic -c alembic.ini upgrade head
python -m backend.cli create-admin
python -m uvicorn backend.main:app --reload
```

`./dev.sh db`, `hdfs`, `backend`, `stop`, and `reset` control local services. `reset` removes Compose volumes and is destructive; it is unrelated to the safer database-only reset below. Swagger is at <http://127.0.0.1:8000/docs>. Authenticate with `POST /auth/login`, then use Swagger's **Authorize** button with `Bearer <access_token>`. Application login accounts live in `accounts`, separate from course `users`.

## Course schema and placement

The single Alembic revision, `0001_initial_schema`, describes the final course schema. `upgrade head` connects to DBMS1 and DBMS2; the five course tables exist on both, while `accounts`, `audit_logs`, and `database_registry` are created only on DBMS1.

| Table | Placement |
| --- | --- |
| `users` | `region=Beijing` on DBMS1; `region=HongKong` on DBMS2 |
| `articles` | `category=science` on both DBMSs; `technology` on DBMS2 |
| `reads` | follows the user's region; no replication |
| `be_read` | follows Article placement: science on both, technology on DBMS2 |
| `popular_rank` | daily on DBMS1; weekly and monthly on DBMS2 |

Placement functions are in `backend/db/sharding.py`. Science metadata writes attempt both replicas and compensate on failure; partial failures are reported for operator retry. `uid`/region and `aid`/category are immutable placement keys. Global searches query the required fragments and paginate after merging.

The source generator spells the agreement column `agreeOrNot`; the course model/API preserves the assignment's `aggreeOrNot` spelling. Generator IDs are strings and timestamps are 13-digit epoch milliseconds stored as ASCII strings. `preferTags` and `articleTags` are scalar strings in the generator. `image` is a comma-separated filename string with a trailing comma, normalized to a JSON list in MySQL. Region `Hong Kong` is normalized to the course placement label `HongKong`.

## Generator archive and bulk load

The supplied archive is `Sujet/db-generation.rar`. It is RAR v5; `7z` 16.02 could not open it in this environment, while `bsdtar` listed and extracted it. The generator scripts and assets were inspected after extracting into a temporary directory; no generator was run and no large dataset was generated. Extract it locally with:

```bash
mkdir -p /tmp/db-generation
bsdtar -xf Sujet/db-generation.rar -C /tmp/db-generation
```

The relational scripts produce `user.sql`, `article.sql`, and `user_read.sql`, plus `articles/article{aid}/` content folders. Each SQL file has DDL followed by an `INSERT INTO ... VALUES` block, one double-quoted tuple per line, then `UNLOCK TABLES`. The loader parses only those INSERT blocks; it never executes SQL DDL/DROP statements. Text files are named `text_a{aid}.txt`; images use `image_a{aid}_{n}.jpg`; optional videos use `video_a{aid}_video.flv`.

The scripts have no size CLI flags: they each generate 10,000 users, 10,000 articles, and 1,000,000 reads. The 10G/50G/100G variants change the video probability to 5%/40%/90%, respectively. This differs from the tutorial's general 5% claim. The actual source creates one to three images per article, also differing from the tutorial's one-to-five claim. These scripts can create very large outputs; do not run them casually.

After schema migration and HDFS startup, load a directory produced by a script:

```bash
python -m backend.cli load-data --generator-dir /tmp/db-generation --batch-size 500 --max-file-bytes 134217728
```

The loader streams SQL rows and writes bounded batches (1–5000 rows; default 500). It uploads one content file at a time; `--max-file-bytes` defaults to 128 MiB. Identical SQL rows and matching HDFS content are counted as skipped; changed SQL values are upserted, and changed file bytes replace the same article path. SQL and HDFS are not one transaction: reports separate SQL row failures from content-file failures, and rerunning retries content transfers. An article's metadata can exist while one of its HDFS files is missing; check `content_failures` before considering a load complete. The report includes rows read/written/skipped/failed, per-DBMS placements, replicated rows, and files uploaded/skipped/failed.

## API

All catalogue endpoints require a login. Writes and derived rebuilds require `ADMIN` or `RADIOLOGIST`; administration requires `ADMIN`.

| Area | Routes |
| --- | --- |
| Users | `GET/POST /catalog/users`, `GET/PUT /catalog/users/{uid}` |
| Articles | `GET/POST /articles`, `GET/PUT /articles/{aid}` |
| Article content | `POST /articles/{aid}/contents/{text\|image\|video}`, `GET /articles/{aid}/contents/{filename}` |
| Reads | `GET/POST /reads`, `PUT /catalog/users/{uid}/reads/{read_id}`, `GET /catalog/users/{uid}/reads` |
| Derived data | `POST /admin/derived/be-read/rebuild`, `GET /be-read`, `POST /admin/derived/popular-rank/rebuild`, `GET /popular-rank/{daily\|weekly\|monthly}` |
| Health and monitoring | `GET /health`, `/health/ready`, `/health/hdfs`; `GET /admin/monitoring/databases`, `/hdfs`, `/databases/standby` |
| Advanced administration | See below |

List endpoints accept `offset` and `limit` (maximum 100). Article uploads accept one file per request and are bounded by `ARTICLE_CONTENT_MAX_BYTES` (128 MiB by default). HDFS stores content under `/articles/article{aid}/...`; MySQL stores filenames, not file bytes.

### Derived data rules

The course materials do not define aggregation windows or a Popular-Rank score. Be-Read is therefore a repeatable, global aggregation of all Read rows: `readNum` and action counters count events; each UID list is sorted and unique. Popular-Rank uses `read events + agree events + comment events + share events`, sorts ties by `aid`, and returns at most five article IDs. Daily uses the UTC day containing the latest source Read timestamp; weekly and monthly use the seven- and thirty-day windows ending at that timestamp. Anchoring to source data keeps results reproducible for the generator's historical timestamps. Rank retrieval also returns article records, including HDFS references. Rebuilds are idempotent upserts but can partially complete across DBMSs; rerun after resolving a failure.

## DBMS observability

`GET /admin/monitoring/databases` reports each DBMS's connection status and observed server location, expected course tables, InnoDB table row estimates and sizes, Science replica row counts/digests, and available MySQL global status counters (uptime, connections, queries, and command counters). The API returns `null` estimates or an unavailable state when MySQL does not provide a measurement; `TABLE_ROWS` is an estimate, not an exact count. Measurements include a source and observation time. HDFS metrics remain supplementary at `/admin/monitoring/hdfs`.

## Optional advanced DBMS operations

These are local coursework mechanisms, not production-grade failover or orchestration. Provision services using fixed Compose profiles and `.env.example` settings; API requests cannot supply arbitrary hosts, commands, containers, or paths. Operations require ADMIN, are audited, and use an in-process lock where relevant.

### Standby

`infra/mysql/` configures one MySQL replica for each primary with GTID replication and read-only state. Start the configured services with `./dev.sh standby`. `GET /admin/monitoring/databases/standby` reports replication status and lag. Promotion requires reviewing this report and explicitly posting `{"confirm":true}` to `/admin/monitoring/databases/{DBMS1|DBMS2}/standby/promote`. The API checks replication and table digests, fences the primary, then makes the standby writable. It does not update `.env` or reroute the running API: update the matching host/port and restart FastAPI before writes. If promotion fails after fencing, the primary remains fenced for operator recovery. No automatic failover or failback is implemented.

### DBMS expansion and retirement

`./dev.sh dbms3` starts the fixed DBMS3 Compose profile. Configure its credentials in `.env`; `POST /admin/monitoring/databases/expand` validates a distinct writable endpoint, copies and verifies Science articles and Be-Read, and registers it as an additional Science replica. Required User, Read, and Technology placements remain on DBMS1/DBMS2. `POST /admin/monitoring/databases/DBMS3/retire` with `{"dry_run":true}` simulates retirement; `false` retires the registry entry only after replica verification. It never removes server data or a volume. DBMS1/DBMS2 retirement is refused. Expansion does not rebalance other fragments.

### Inter-data-center copy

`infra/compose.dc2.yaml` defines a separately configured destination. Start it with `docker compose --project-name dc2 --env-file .env -f infra/compose.dc2.yaml up -d --wait`. Configure `DC2_*` in `.env`. `POST /admin/migrations/interdc` starts a bounded, idempotent copy of assigned MySQL fragments and `/articles` HDFS files; poll `GET /admin/migrations/interdc` or `GET /admin/migrations/interdc/{operation_id}`. It verifies row counts and SHA-256, preserves the source, and does not change routing. Progress is in memory and is lost if FastAPI restarts; retry to resume. No live cutover or automatic source deletion is implemented. These optional workflows are described in code but have not been verified against live database services in this environment.

## Database-only reset

The old PACS data can be discarded. To reinitialize only the configured application databases while leaving MySQL/HDFS containers and all Docker volumes intact, start DBMS1/DBMS2, configure `.env`, then run from the repository root:

```bash
./scripts/reset-course-db.sh
```

The script requires typing the exact database name, writes `mysqldump` backups under `backups/`, drops/recreates only `MYSQL_DATABASE` on DBMS1 and DBMS2, and applies the sole `0001_initial_schema` Alembic revision. It does not touch HDFS, Docker volumes, or create an admin login. Review and retain the generated backups. To remove old PACS HDFS files, first inspect with `hdfs dfs -ls -R /pacs`; only if confirmed disposable, remove that path explicitly with `hdfs dfs -rm -r /pacs`. Do not use `docker compose down --volumes` for this reset.

## Development checks

```bash
python -m pip install -r backend/requirements-dev.txt
ruff check backend docker_manager tests
python -m pytest -m "not integration" -q
```

Reduced synthetic integration tests are opt-in with `RUN_INTEGRATION_TESTS=1`. They require configured MySQL/HDFS and optional DBMS3, standby, and DC2 services. No CI or test command should generate the course's 10 GB+ datasets or delete existing volumes.

## Backend layout

```text
backend/
├── api/                 # HTTP routers, auth dependencies, errors, audit
├── core/                # settings and domain errors
├── db/                  # connections, course models, placement, repositories
├── migrations/          # one initial schema revision
├── schemas/              # request and response models
├── services/             # catalogue, bulk load, monitoring and operations
├── storage/              # WebHDFS client
├── cli.py                # admin account and generator loader commands
└── main.py               # FastAPI application setup
docker_manager/           # isolated allowlisted container operations
infra/                    # Compose projects and MySQL/Hadoop configuration
scripts/                  # database-only reset helper
tests/                    # unit and opt-in integration coverage
```
