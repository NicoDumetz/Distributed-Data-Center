# Distributed Data Center

This educational mini-PACS uses FastAPI, React with TypeScript, two horizontally partitioned MySQL databases, and Hadoop HDFS. MySQL stores patient, study, series, and instance metadata; DICOM files remain in HDFS.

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

The HDFS image is the Apache-published `ghcr.io/apache/hadoop:3.4.3` for all three nodes. Using one pinned upstream version keeps their Hadoop protocols compatible and avoids relying on older third-party images. The NameNode UI and WebHDFS are available at <http://localhost:9870>; the NameNode RPC port is `8020`. HDFS metadata and each DataNode's blocks persist in separate Docker volumes. WebHDFS is enabled with a replication factor of two for the two DataNodes. DataNode HTTP ports are published on `19864` and `19865` so a backend launched on the host can follow WebHDFS redirects; these host ports can be changed with `HDFS_DATANODE1_PORT` and `HDFS_DATANODE2_PORT`.

For this local, non-Kerberized setup, `HDFS_WEBHDFS_USER` defaults to `hadoop`, matching the NameNode process identity configured in Compose. Hadoop applies HDFS directory permissions to the WebHDFS user, and the NameNode process identity is the HDFS superuser; see the [Hadoop 3.4.3 permissions guide](https://hadoop.apache.org/docs/r3.4.3/hadoop-project-dist/hadoop-hdfs/HdfsPermissionsGuide.html). Keep this development configuration on a trusted local machine.

From the repository root, install the FastAPI backend dependencies:

```bash
python -m venv backend/.venv
source backend/.venv/bin/activate
python -m pip install -r backend/requirements.txt
python -m alembic -c alembic.ini upgrade head
python -m uvicorn backend.main:app --reload
```

Run the backend from the repository root so the `backend` package imports resolve correctly.

The API health endpoints are <http://127.0.0.1:8000/health> and <http://127.0.0.1:8000/health/hdfs>. The HDFS check calls WebHDFS `GETHOMEDIRECTORY` and returns HTTP `503` while HDFS is unavailable. `HDFS_WEBHDFS_URL`, `HDFS_WEBHDFS_USER`, and `HDFS_WEBHDFS_TIMEOUT` in `.env` configure that check. MySQL DBMS1 and DBMS2 are exposed on their configured host ports (defaults `3308` and `3307`).

## Local PACS API

The API is for local demonstrations with synthetic or anonymized data. Catalogue, import and download operations require authentication; the application is not suitable for real patient data. This warning is also shown in Swagger at <http://localhost:8000/docs>.

| Resource | Endpoints |
| --- | --- |
| Patients | `POST /patients`, `GET /patients`, `GET /patients/{issuer_of_patient_id}/{patient_code}`, `PUT /patients/{issuer_of_patient_id}/{patient_code}`, `DELETE /patients/{issuer_of_patient_id}/{patient_code}` |
| Studies | `POST /studies`, `GET /studies`, `GET /studies/{study_instance_uid}`, `PUT /studies/{study_instance_uid}`, `DELETE /studies/{study_instance_uid}` |
| Series | `POST /series`, `GET /series`, `GET /series/{series_instance_uid}`, `PUT /series/{series_instance_uid}`, `DELETE /series/{series_instance_uid}` |
| Instances | `POST /instances` (multipart DICOM import), `GET /instances`, `GET /instances/{sop_instance_uid}`, `GET /instances/{sop_instance_uid}/file`, `DELETE /instances/{sop_instance_uid}` |

List endpoints return `{items, total, offset, limit}` and accept `offset` (0–10000) and `limit` (1–100). Global lists query both fragments and merge a stable sort before pagination. Supplying both patient identity fields to a study or instance search routes the query to that patient's fragment. Patient identifiers in all API requests and responses use `(issuer_of_patient_id, patient_code)`; local patient IDs and fragment names are never returned. Study creation and its optional series use one transaction.

Instance import accepts a DICOM Part 10 file only. The backend validates it, extracts patient/study/series/instance metadata, computes SHA-256, uploads through WebHDFS, and marks the row `STORED` only after HDFS confirms the write. `IssuerOfPatientID` is used when present; otherwise the configurable local `DICOM_DEFAULT_ISSUER` (example: `DEMO-HOSPITAL`) supplies the namespace. Identical SOP Instance UID and content hash is idempotent; a different hash for an existing SOP UID returns `409`. Instance metadata has no `PUT` endpoint because it is derived from the source DICOM file. Deletes respect foreign keys; a patient, study, or series with linked records cannot be deleted. Instance deletion removes the HDFS file and metadata together, with a best-effort file restore if the database delete fails.

## Backend structure

```text
backend/
├── api/                 # FastAPI dependencies, middleware, routers and HTTP errors
│   └── routes/          # Health, auth, users, patients, studies, series, instances
├── cli.py               # Interactive first-admin setup
├── core/                # Runtime settings and domain errors
├── db/                  # Models, connections, sharding and repositories
├── migrations/          # Alembic schema revisions
├── schemas/             # Pydantic request/response models
├── services/            # Business rules and cross-fragment coordination
├── storage/             # WebHDFS client
└── main.py              # Application setup
tests/                   # Fast unit and opt-in integration tests
```

`pydicom` validates and reads DICOM metadata; `python-multipart` supports Swagger file uploads. Instance file bytes are stored in HDFS, never in MySQL. WebHDFS errors return `503`; failed imports are logged and leave an instance row marked `FAILED` when the database remains available. WebHDFS redirects to the DataNode HTTP hostname, so Compose pins the advertised names and publishes those HTTP ports for a host-run backend.

## Authentication, roles and audit

Catalogue, import and download routes require a bearer token. `ADMIN` can manage users and delete resources; `RADIOLOGIST` can read the catalogue and import or download DICOM files. Passwords are salted PBKDF2-HMAC-SHA256 hashes. Access tokens use HS256 and expire after `AUTH_TOKEN_EXPIRE_MINUTES`; configure `AUTH_JWT_SECRET` to a randomly generated value of at least 32 characters before using login:

```bash
openssl rand -hex 32
```

Copy the generated value into your local, ignored `.env`. No account is created automatically. After the schema migration, you can create the first administrator interactively:

```bash
python -m backend.cli create-admin
```

Or set `ADMIN_USERNAME` and `ADMIN_PASSWORD` in `.env` and explicitly create it from those values:

```bash
python -m backend.cli create-admin --from-env
```

Use `POST /auth/login` in Swagger to obtain a token and the **Authorize** button to try protected operations. `GET /auth/me` returns the current account. User administration is under `/users`; responses never include password hashes. `GET /health` and `GET /health/hdfs` remain public. `GET /health/ready` reports each MySQL, WebHDFS, NameNode and expected DataNode check and returns `503` while a required dependency is unavailable.

Important authentication, account, catalogue, import, download, delete and failure events are written to DBMS1's `audit_logs`. Target identifiers are hashed and audit details are restricted to operational metadata; passwords, tokens, patient names and file contents are not recorded. An audit write failure is logged without replacing the underlying HTTP result. This authentication layer is intended for local educational demonstrations with synthetic or anonymized data; it has not undergone a production security review and is not suitable for real patient data.

## Tests and CI

Install the pinned development tools and run quick tests and lint from the repository root:

```bash
python -m pip install -r backend/requirements-dev.txt
ruff check backend tests
python -m pytest -m "not integration" -q
```

Integration tests require both MySQL databases and HDFS to be running and migrated. They create only synthetic data:

```bash
docker compose --env-file .env -f infra/compose.yaml up -d --wait dbms1 dbms2 namenode datanode1 datanode2
python -m alembic -c alembic.ini upgrade head
RUN_INTEGRATION_TESTS=1 python -m pytest -m integration -q
```

GitHub Actions runs lint, quick tests, Compose validation, backend image build, and integration tests. The integration job verifies `upgrade head`, `downgrade base`, and `upgrade head` against both fresh MySQL services. A version tag such as `v1.0.0` publishes `ghcr.io/<owner>/<repository>/backend` only after all CI jobs pass; no deployment target is configured.

To recreate only the local MySQL schemas with the single initial migration, stop the backend and run:

```bash
python -m alembic -c alembic.ini downgrade base
python -m alembic -c alembic.ini upgrade head
```

This removes MySQL tables and their rows. It does not remove Docker volumes or HDFS data. Do not run the downgrade if you need to keep local MySQL records.

## Database schema and partitioning

The clinical schema is identical in DBMS1 and DBMS2. All tables use InnoDB and local foreign keys; DICOM UIDs use ASCII strings with a maximum length of 64 characters.

| Table | Main columns and constraints | Placement |
| --- | --- | --- |
| `patients` | Internal ID; patient code and issuer (unique pair); optional birth date and sex; creation and update timestamps | Both fragments |
| `studies` | Study Instance UID primary key; local patient foreign key; optional Study ID, accession number, date, time, and description; received timestamp | Both fragments |
| `series` | Series Instance UID primary key; local study foreign key; modality; optional series number, description, and body part | Both fragments |
| `instances` | SOP Instance UID primary key; local series foreign key; SOP Class UID; optional instance number and transfer syntax; unique logical HDFS path; byte size, SHA-256, `PENDING`/`STORED`/`FAILED` state, received timestamp | Both fragments |
| `users` | Unique username; password hash only; `ADMIN` or `RADIOLOGIST` role; active flag; creation and update timestamps | DBMS1 only |
| `audit_logs` | Optional user foreign key; action; target type and ID; result; event time; optional JSON details | DBMS1 only |

Indexes cover patient/date study lookup, study-to-series lookup, modality, series-to-instance lookup, and audit user/event-time lookup. Instance rows store only the logical HDFS path, size, SHA-256 checksum, and storage state; DICOM file contents are not stored in MySQL.

Every patient and all related studies, series, and instances are assigned to one fragment. The backend selects it from the pseudonymized identity `(issuer_of_patient_id, patient_code)`: trim surrounding whitespace, normalize Unicode to NFC, preserve case and internal whitespace, then hash the UTF-8 encoding of `issuer + NUL + code` with SHA-256. If the low bit of the first digest byte is `0`, the patient goes to DBMS1; otherwise to DBMS2. Empty values and embedded NUL characters are rejected. This rule is stable across processes and does not use Python's randomized `hash()`. The fragment name is an internal backend detail and is not selected or returned by the frontend.

`patients.id` is an auto-increment key local to its fragment, so it is not a global patient identifier and must not be used alone in an API reference. Patient operations resolve `(issuer_of_patient_id, patient_code)` server-side and use the existing selector to choose a fragment. DICOM study, series, and SOP Instance UIDs remain their respective identifiers.

Global `users` and `audit_logs` tables exist only in DBMS1. They are centralized there rather than duplicated across clinical fragments. Audit `details` must contain only safe operational metadata; do not put patient names or DICOM content in it.

Connection settings are read from `.env`: `DBMS1_HOST`, `DBMS1_PORT`, `DBMS1_USER`, and `DBMS1_ROOT_PASSWORD`, with the corresponding DBMS2 values. Both databases use `MYSQL_DATABASE`. SQLAlchemy supplies the models and sessions; PyMySQL is the MySQL driver; Alembic applies versioned migrations. `backend/db/connection.py` exposes a patient-routed session, a DBMS1 global session, and sessions for both clinical fragments; the catalogue services use these sessions for local and global operations.

Apply the migration to both databases after the dependencies are installed:

```bash
python -m alembic -c alembic.ini upgrade head
```

`backend/migrations/env.py` opens a connection to each configured database and runs the same revision stream on both, setting `connection.info["database_fragment"]` for the revision. The single initial migration creates `patients`, `studies`, `series`, and `instances` on both fragments, plus `users` and `audit_logs` only on DBMS1. Its downgrade removes those same tables in reverse foreign-key order. Alembic records the revision separately in each database; if one database finishes while the other is unavailable, rerunning the command applies the revision to the unfinished database.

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
./dev.sh reset
```

`status` shows the container status. Before starting Docker services, the launcher checks their published ports and stops with a message if a port is already occupied. `stop` stops the full stack if it was started with `./dev.sh`; otherwise, it stops the containers. It preserves their data volumes.

`reset` asks you to type `RESET`, then deletes and recreates the MySQL and HDFS volumes, reapplies the initial migration, and creates the admin account using `ADMIN_USERNAME` and `ADMIN_PASSWORD` from `.env`. This permanently erases all local database and HDFS data. It leaves the infrastructure running; start the backend with `./dev.sh backend`. Use `./dev.sh --help` to show the available options. When running an individual foreground mode (`backend` or `front`), press `Ctrl+C` in that terminal to stop it.
