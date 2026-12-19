# Distributed Data Center

Course project for Distributed Database Systems. The backend uses FastAPI, two MySQL DBMSs for the prescribed fragments, and HDFS for article content. Use synthetic or anonymized data only; the unauthenticated catalogue is not intended for production personal data.

## Local development

Run commands from the repository root. Copy `.env.example` to `.env`, then set local secrets (especially `AUTH_JWT_SECRET` and `ADMIN_PASSWORD`). Do not commit `.env`. `./dev.sh backend` and `./dev.sh all` create the configured administrator from `.env` when it is missing; an existing account and password are left unchanged.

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

`./dev.sh all` starts the Docker manager along with the databases, HDFS, backend, and frontend; set a random `DOCKER_MANAGER_TOKEN` of at least 32 characters in `.env` first. `./dev.sh db`, `hdfs`, `backend`, `manager`, `stop`, and `reset` control local services. `reset` removes Compose volumes and is destructive; it is unrelated to the safer database-only reset below. Swagger is at <http://127.0.0.1:8000/docs>. Authenticate with `POST /auth/login`, then use Swagger's **Authorize** button with `Bearer <access_token>`. Application login accounts live in `accounts`, separate from course `users`.

## Course schema and placement

Alembic applies a single revision, `0001_initial_schema`, to both DBMSs. The five course tables exist on both fragments. DBMS1 also holds accounts, audit logs, the database registry, migration and bulk-load operations, HDFS checksums, and the global registries and sequences for user and article IDs.

For a fresh installation, run `python -m alembic -c alembic.ini upgrade head`. If both databases already applied the former `0002_article_aids` revision, verify that DBMS1 contains `article_aid_registry` and `article_aid_sequence` with sequence row `id=1`. After confirming the schema matches, run `python -m alembic -c alembic.ini stamp --purge 0001_initial_schema` once to align the version markers. Stamping only changes Alembic metadata. An older installation at the original `0001_initial_schema` without the article ID tables needs those tables and the sequence row added before using automatic article IDs.

Omit `aid` when calling `POST /articles` to receive the next numeric ID as a string. The first reservation checks both fragments for existing numeric IDs. Explicit IDs and generator imports remain supported and advance the sequence when numeric. A failed write can leave a gap. Both science copies share the same ID and timestamp. Updates must supply the original `aid`.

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

The scripts have no size CLI flags: they each generate 10,000 users, 10,000 articles, and 1,000,000 reads. The 10G/50G/100G variants change the video probability to 5%/40%/90%, respectively. This differs from the tutorial's general 5% claim. The actual source creates one to three images per article, also differing from the tutorial's one-to-five claim. A separately customized 20 GB dataset made by changing video probability is not a standard generator variant. These scripts can create very large outputs; do not run them casually.

After schema migration and HDFS startup, load a directory produced by a script:

```bash
python -m backend.cli load-data --generator-dir /tmp/db-generation --batch-size 500 --max-file-bytes 134217728
```

The loader first waits for the NameNode to leave safe mode (default 300 seconds; configurable with HDFS_SAFE_MODE_WAIT_SECONDS). It streams SQL rows and writes bounded batches (1–5000 rows; default 500). Source files are SHA-256 hashed in 1 MiB chunks; HDFS transient errors use bounded exponential retries (HDFS_RETRY_ATTEMPTS, HDFS_RETRY_BACKOFF_SECONDS). After a confirmed upload, DBMS1's checksum registry stores the source SHA-256 plus the NameNode's HDFS checksum algorithm/value and file length. On later retries, the loader checks source SHA-256, HDFS length, and the actual HDFS checksum metadata; it does not download existing file contents. The HDFS checksum is a Hadoop block checksum, not a SHA-256 and is never compared to the source SHA-256. An existing file without a trusted registry entry is overwritten from the source once, even if its length matches; this establishes a trustworthy baseline without downloading it from HDFS. New writes are checked for expected length and checksum availability before saving the registry record. If an HDFS object changes after its baseline was recorded, checksum comparison detects it and the loader rewrites it. Identical SQL rows and indexed HDFS content are skipped; changed SQL values are upserted. SQL and HDFS are not one transaction: reports separate row and file failures, and retries are idempotent. Check content_failures before considering a load complete.

Checkpoint writes for HDFS files are batched by `--checkpoint-files` (default 100) or `--checkpoint-seconds` (default 10), whichever is reached first, and flushed at the end of the content phase. The interval is checked between file transfers, not during a transfer. Successfully committed SQL batches record their source line using `--batch-size`. After interruption, the SQL input is scanned to the recorded line and only uncheckpointed batches are replayed. HDFS replay uses the existing SHA-256 and Hadoop checksum verification and retries; transfers remain sequential. A SQL checkpoint failure aborts the load and is reported separately from a file-transfer failure. Earlier successful writes remain available for idempotent recovery. Reports after resume describe work in that invocation, not cumulative throughput across attempts.

The loader records completed SQL-table stages and individually verified HDFS content paths in DBMS1's `bulk_load_operations` table, included in the initial migration. A source manifest derived from the SQL and referenced file metadata gives a stable load ID; resume rejects a changed source and a MySQL advisory lock prevents concurrent runs of the same ID. An interrupted load skips completed tables and content files; an incomplete SQL table is replayed through its idempotent upserts. Re-running a completed CLI load preserves the existing report contract by replaying idempotent SQL rows while skipping verified HDFS content. The admin Monitoring page can start/resume and track the configured local dataset by setting `COURSE_GENERATOR_DIR` in `.env`. Apply the initial schema with `python -m alembic -c alembic.ini upgrade head` after recreating the empty databases.

`GET /admin/monitoring/reconciliation` is a read-only simulation comparing article content references from DBMS1/DBMS2, HDFS `/articles`, and stored checksum metadata. It reports missing files, unreferenced HDFS files, mismatched checksums, and files without a checksum record. Missing or changed files are not automatically overwritten. An orphan can only be removed through `POST /admin/monitoring/reconciliation/orphans/delete` with its exact path and `{"confirm":true}`; the endpoint rechecks the reference before deleting that one file and its checksum entry. No volume is removed.

For FastAPI on the host, use HDFS_CLIENT_MODE=host, NameNode URL http://127.0.0.1:9870, DataNode hosts 127.0.0.1, and published ports 19864/19865. For FastAPI inside the same Compose network, use HDFS_CLIENT_MODE=compose, HDFS_WEBHDFS_URL=http://namenode:9870, DataNode hosts datanode1/datanode2, and internal DataNode port 9864. Do not use localhost for container-to-container HDFS traffic.

## API

All catalogue endpoints require a login. Writes and derived rebuilds require `ADMIN` or `RADIOLOGIST`; administration requires `ADMIN`.

| Area | Routes |
| --- | --- |
| Users | `GET/POST /catalog/users`, `GET/PUT /catalog/users/{uid}` |
| Articles | `GET/POST /articles`, `GET/PUT /articles/{aid}` |
| Article content | `POST /articles/{aid}/contents/{text\|image\|video}`, `GET /articles/{aid}/contents/{filename}` |
| Reads | `GET/POST /reads`, `PUT /catalog/users/{uid}/reads/{read_id}`, `GET /catalog/users/{uid}/reads` |
| Derived data | `POST /admin/derived/be-read/rebuild`, `GET /be-read`, `POST /admin/derived/popular-rank/rebuild`, `GET /popular-rank/{daily\|weekly\|monthly}` |
| Health and monitoring | `GET /health`, `/health/ready`, `/health/hdfs`; `GET /admin/monitoring/databases`, `/hdfs`, `/databases/standby`, `/reconciliation`; `POST /admin/monitoring/reconciliation/orphans/delete`; `GET/POST /admin/monitoring/loader`, `/loader/resume` |
| Advanced administration | See below |

List endpoints accept `offset` and `limit` (maximum 100). Article uploads accept one file per request and are bounded by `ARTICLE_CONTENT_MAX_BYTES` (128 MiB by default). HDFS stores content under `/articles/article{aid}/...`; MySQL stores filenames, not file bytes.

### Derived data rules

The course materials do not define aggregation windows or a Popular-Rank score. Be-Read is therefore a repeatable, global aggregation of all Read rows: `readNum` and action counters count events; each UID list is sorted and unique. GET /be-read returns `total` as the logical number of matching articles and `physical_total` as the row count including replicas. Its query reads one canonical copy per logical result and counts each assigned fragment separately. Popular-Rank uses `read events + agree events + comment events + share events`, sorts ties by `aid`, and returns at most five article IDs. Daily uses the UTC day containing the latest source Read timestamp; weekly and monthly use the seven- and thirty-day windows ending at that timestamp. Anchoring to source data keeps results reproducible for the generator's historical timestamps. Rank retrieval also returns article records, including HDFS references. Rebuilds are idempotent upserts but can partially complete across DBMSs; rerun after resolving a failure.

## DBMS observability

`GET /admin/monitoring/databases` reports each DBMS's connection status and observed server location, expected course tables, InnoDB table row estimates and sizes, Science replica row counts/digests, and available MySQL global status counters (uptime, connections, queries, and command counters). The API returns `null` estimates or an unavailable state when MySQL does not provide a measurement; `TABLE_ROWS` is an estimate, not an exact count. Measurements include a source and observation time. HDFS metrics remain supplementary at `/admin/monitoring/hdfs`.

## Optional advanced DBMS operations

These are local coursework mechanisms, not production-grade failover or orchestration. Provision services using fixed Compose profiles and `.env.example` settings; API requests cannot supply arbitrary hosts, commands, containers, or paths. Operations require ADMIN, are audited, and use an in-process lock where relevant.

### Standby

infra/mysql configures one MySQL 8.4 replica for each primary with GTID replication. Fresh standby initialization waits for the source TCP endpoint and replication account, imports the source database, then configures and starts replication before persisting read_only and super_read_only; this keeps the final server read-only after Docker's initialization server restarts and across container restarts. GET_SOURCE_PUBLIC_KEY=1 enables caching_sha2_password key retrieval. Compose waits for standby containers to start; the CI workflow separately waits for both replication threads and prints service logs if they do not become active. The init scripts are executable. Start with ./dev.sh standby. GET /admin/monitoring/databases/standby reports replication status and lag. Promotion requires reviewing the report and explicitly posting {"confirm":true} to /admin/monitoring/databases/{DBMS1|DBMS2}/standby/promote. The API checks replication and table digests, fences the primary, then makes the standby writable. It does not update .env or reroute the API: update the matching host/port and restart FastAPI before writes. If promotion fails after fencing, the primary remains fenced for operator recovery. No automatic failover or failback is implemented.

The Monitoring page and standby status endpoint report automatic failover as blocked: this local Compose topology has no independent quorum or fencing witness that can prove the old primary is stopped or isolated. Automatic promotion is therefore intentionally unavailable to avoid split-brain; use only the explicit controlled promotion after reviewing replication status.

### DBMS expansion and retirement

Configure `DBMS3_HOST`, `DBMS3_PORT`, `DBMS3_USER` and `DBMS3_ROOT_PASSWORD` in `.env`. For a configured local host, `./dev.sh all` starts the optional MySQL server on loopback. You can also start it separately with `./dev.sh dbms3`. Starting the server alone does not register a replica.

In **Live Architecture**, an administrator can use **Add DBMS3** to copy Science article metadata and its Be-Read aggregates from DBMS1. The backend checks that DBMS3 is distinct and writable, compares counts and hashes, then registers the verified copy. When active, DBMS3 receives Science creates, edits and content references, plus a refresh after article imports and Be-Read rebuilds. DBMS1 and DBMS2 retain all mandatory placements. A failure of the optional copy leaves successful primary writes intact. **Replicate data** retries the full copy and verification. The diagram shows live DBMS3 counts and animates the request and response.

**Remove DBMS3** previews the matching counts before confirmation. The backend verifies the copy again before marking the registry entry retired. This stops new copies to DBMS3 and retains the server, data and volume. DBMS1 and DBMS2 cannot be retired. Re-adding DBMS3 refreshes the stored copy.

The admin API exposes `GET /admin/monitoring/databases/DBMS3` for status, `POST /admin/monitoring/databases/expand` for registration, `POST /admin/monitoring/databases/DBMS3/replicate` for a full refresh and `POST /admin/monitoring/databases/DBMS3/retire` with `{"dry_run":true}` for preview or `{"dry_run":false}` for confirmed retirement.

### Inter-data-center copy

Configure the `DC2_*` settings from `.env.example` in `.env` before first startup. Choose separate MySQL passwords and restart an already running API after changing its environment.

```bash
./dev.sh dc2          # Start the independent destination and wait for both DataNodes
./dev.sh dc2 status   # Show DC2 containers
./dev.sh dc2 stop     # Remove DC2 containers and network, keeping the volumes
```

The `dc2` Compose project uses `infra/compose.dc2.yaml` and publishes ports on loopback. The default NameNode UI is <http://127.0.0.1:19870>. Starting or stopping DC2 leaves DC1 running. Starting DC2 does not trigger a migration.

POST /admin/migrations/interdc starts or resumes a bounded copy of assigned MySQL fragments, the global user UID registry, and /articles HDFS files; poll GET /admin/migrations/interdc or GET /admin/migrations/interdc/{operation_id}. Progress, errors, lease, and source/destination identifiers are stored in DBMS1's migration_operations table. A unique active-operation slot plus an expiring database lease prevents concurrent workers from claiming the same migration; retrying after a worker/app restart resumes the idempotent copy. It verifies row counts and SHA-256, preserves the source, and does not change routing. No live cutover or automatic source deletion is implemented.

## Database-only reset

The old PACS data can be discarded. To reinitialize only the configured application databases while leaving MySQL/HDFS containers and all Docker volumes intact, start DBMS1/DBMS2, configure `.env`, then run from the repository root:

```bash
./scripts/reset-course-db.sh
```

The script requires interactive confirmation of the exact database name. For automation, --yes is explicit and prints both database targets before backup or reset. A piped confirmation without --yes is rejected. It writes mysqldump backups under backups/, drops/recreates only MYSQL_DATABASE on DBMS1 and DBMS2, then applies Alembic head. It does not touch HDFS, Docker volumes, or create an admin login. Review and retain generated backups. Do not use docker compose down --volumes for this reset.

## Development checks

```bash
python -m pip install -r backend/requirements-dev.txt
ruff check backend docker_manager tests
python -m pytest -m "not integration" -q
```

Reduced synthetic integration tests are opt-in with RUN_INTEGRATION_TESTS=1. The fresh-standby startup integration uses RUN_STANDBY_COMPOSE_TEST=1 to create a randomly named isolated Compose project and temporary MySQL volumes; cleanup is scoped to that project. Tests must not run the full course generator or touch an existing service/volume.

## Backend layout

```text
backend/
├── api/                 # HTTP routers, auth dependencies, errors, audit
├── core/                # settings and domain errors
├── db/                  # connections, course models, placement, repositories
├── migrations/          # Alembic schema migrations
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
