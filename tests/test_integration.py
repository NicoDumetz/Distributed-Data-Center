import json
import os
import subprocess
import sys
from pathlib import Path
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import pytest
from sqlalchemy import select
from backend.db.connection import openSession
from backend.db.course_models import Article, BeRead, Read, User
from backend.db.models import UserUidRegistry
from backend.db.sharding import DatabaseFragment, articleFragments, readFragment, selectUserFragment
from backend.schemas.users import UserCreate
from backend.services.users import createUser
from backend.services.bulk_loader import loadGeneratedDataset
from backend.storage import storage

pytestmark = pytest.mark.integration


class ApiResponse:
    def __init__(self, status_code: int, content: bytes) -> None:
        self.status_code, self.content = status_code, content

    def json(self):
        return json.loads(self.content) if self.content else None


class ApiClient:
    def __init__(self, base_url: str) -> None:
        self.base_url, self.headers = base_url, {}

    def request(self, method: str, path: str, json_body=None, files=None):
        headers = dict(self.headers)
        if files:
            boundary = uuid.uuid4().hex
            filename, content, content_type = files["file"]
            body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\nContent-Type: {content_type}\r\n\r\n".encode() + content + f"\r\n--{boundary}--\r\n".encode())
            headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
        elif json_body is not None:
            body = json.dumps(json_body).encode()
            headers["Content-Type"] = "application/json"
        else:
            body = None
        request = Request(f"{self.base_url}{path}", data=body, headers=headers, method=method)
        try:
            with urlopen(request, timeout=120) as response:
                return ApiResponse(response.status, response.read())
        except HTTPError as error:
            return ApiResponse(error.code, error.read())

    def get(self, path: str):
        return self.request("GET", path)

    def post(self, path: str, json=None, files=None):
        return self.request("POST", path, json, files)

    def put(self, path: str, json=None):
        return self.request("PUT", path, json)


@pytest.fixture(scope="module")
def client():
    if os.getenv("RUN_INTEGRATION_TESTS") != "1":
        pytest.skip("Set RUN_INTEGRATION_TESTS=1 after starting both MySQL/HDFS centers and applying migrations")
    suffix = uuid.uuid4().hex[:8]
    username = f"ci-admin-{suffix}"
    createUser(UserCreate(username=username, password="Synthetic-CI-password-42", role="ADMIN"))
    port = 8765
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", str(port)])
    test_client = ApiClient(f"http://127.0.0.1:{port}")
    try:
        for _ in range(60):
            try:
                if test_client.get("/health").status_code == 200:
                    break
            except (URLError, TimeoutError):
                time.sleep(1)
        else:
            pytest.fail("FastAPI server did not become ready")
        login = test_client.post("/auth/login", json={"username": username, "password": "Synthetic-CI-password-42"})
        assert login.status_code == 200
        test_client.headers["Authorization"] = f"Bearer {login.json()['access_token']}"
        yield test_client
    finally:
        server.terminate()
        server.wait(timeout=10)


def test_fragmentRulesAndCourseCrud(client):
    suffix = uuid.uuid4().hex[:10]
    users = [
        {"uid": f"beijing-{suffix}", "name": "Synthetic Beijing", "region": "Beijing", "preferTags": "science", "obtainedCredits": 5},
        {"uid": f"hongkong-{suffix}", "name": "Synthetic HongKong", "region": "HongKong", "preferTags": "technology", "obtainedCredits": 8},
    ]
    created = [client.post("/catalog/users", json=item) for item in users]
    assert [item.status_code for item in created] == [201, 201]
    assert selectUserFragment("Beijing") is DatabaseFragment.DBMS1
    assert selectUserFragment("HongKong") is DatabaseFragment.DBMS2
    assert readFragment("HongKong") is DatabaseFragment.DBMS2
    assert client.get(f"/catalog/users/{users[0]['uid']}").status_code == 200
    duplicate = {**users[0], "region": "HongKong"}
    assert client.post("/catalog/users", json=duplicate).status_code == 409
    updated = {**users[0], "name": "Synthetic Beijing Updated"}
    updated.pop("uid")
    assert client.put(f"/catalog/users/{users[0]['uid']}", json=updated).status_code == 200

    generated = [client.post("/catalog/users", json={"name": f"Generated {region}", "region": region}) for region in ("Beijing", "HongKong")]
    assert [item.status_code for item in generated] == [201, 201]
    first, second = (item.json()["uid"] for item in generated)
    assert first.isdigit() and int(second) == int(first) + 1
    assert generated[0].json()["id"] == f"user:{first}"

    assert articleFragments("science") == (DatabaseFragment.DBMS1, DatabaseFragment.DBMS2)
    assert articleFragments("technology") == (DatabaseFragment.DBMS2,)

    science = {"aid": f"science-{suffix}", "title": "Synthetic science", "category": "science", "abstract": "synthetic", "articleTags": "demo", "authors": "synthetic", "language": "en", "text": None, "image": [], "video": None}
    technology = {"aid": f"technology-{suffix}", "title": "Synthetic technology", "category": "technology", "language": "en"}
    assert client.post("/articles", json=science).status_code == 201
    assert client.post("/articles", json=technology).status_code == 201
    with openSession(DatabaseFragment.DBMS1) as first, openSession(DatabaseFragment.DBMS2) as second:
        assert first.scalar(select(Article).where(Article.aid == science["aid"])) is not None
        assert second.scalar(select(Article).where(Article.aid == science["aid"])) is not None
        assert first.scalar(select(Article).where(Article.aid == technology["aid"])) is None
        assert second.scalar(select(Article).where(Article.aid == technology["aid"])) is not None
    assert client.get("/articles?category=science&limit=100").json()["total"] >= 1

    read_beijing = {"uid": users[0]["uid"], "aid": science["aid"], "readTimeLength": 45, "aggreeOrNot": True, "commentOrNot": True, "commentDetail": "synthetic", "shareOrNot": False}
    read_hongkong = {"uid": users[1]["uid"], "aid": technology["aid"], "readTimeLength": 30, "aggreeOrNot": False, "commentOrNot": False, "commentDetail": None, "shareOrNot": True}
    assert client.post("/reads", json=read_beijing).status_code == 201
    hk_read = client.post("/reads", json=read_hongkong)
    assert hk_read.status_code == 201
    joined = client.get(f"/catalog/users/{users[1]['uid']}/reads")
    assert joined.status_code == 200
    assert joined.json()["items"][0]["article_title"] == technology["title"]
    assert client.get(f"/reads?uid={users[1]['uid']}").json()["total"] == 1
    read_id = hk_read.json()["id"]
    update_read = {**read_hongkong, "shareOrNot": False}
    assert client.put(f"/catalog/users/{users[1]['uid']}/reads/{read_id}", json=update_read).status_code == 200

    rebuilt = client.post("/admin/derived/be-read/rebuild")
    assert rebuilt.status_code == 200
    aggregate = client.get(f"/be-read?aid={science['aid']}")
    assert aggregate.status_code == 200
    assert aggregate.json()["items"][0]["readNum"] == 1
    ranks = client.post("/admin/derived/popular-rank/rebuild")
    assert ranks.status_code == 200
    ranking = client.get("/popular-rank/daily")
    assert ranking.status_code == 200
    assert science["aid"] in ranking.json()["rank"]["articleAidList"]
    assert any(item["aid"] == science["aid"] for item in ranking.json()["articles"])


def testGeneratedCourseUsersReserveUidsAcrossConcurrentFragments(client):
    barrier = Barrier(2)

    def createUserIn(region: str):
        barrier.wait(timeout=10)
        return client.post("/catalog/users", json={"name": f"Concurrent {region}", "region": region})

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(createUserIn, ("Beijing", "HongKong")))
    assert [response.status_code for response in responses] == [201, 201]
    first_uid, second_uid = (response.json()["uid"] for response in responses)
    assert first_uid != second_uid
    assert client.get(f"/catalog/users/{first_uid}").json()["region"] == "Beijing"
    assert client.get(f"/catalog/users/{second_uid}").json()["region"] == "HongKong"

def testHdfsContentAndDatabaseMonitoring(client):
    suffix, aid = uuid.uuid4().hex[:8], f"content-{uuid.uuid4().hex[:8]}"
    article = {"aid": aid, "title": "Synthetic content", "category": "science", "language": "en"}
    assert client.post("/articles", json=article).status_code == 201
    payload = b"synthetic generated article text"
    stored = client.post(f"/articles/{aid}/contents/text", files={"file": (f"text-{suffix}.txt", payload, "text/plain")})
    assert stored.status_code == 200
    assert stored.json()["state"] == "STORED"
    detail = client.get(f"/articles/{aid}")
    assert detail.json()["text"] == f"text-{suffix}.txt"
    downloaded = client.get(f"/articles/{aid}/contents/text-{suffix}.txt")
    assert downloaded.status_code == 200
    assert downloaded.content == payload
    nested = b"synthetic nested image"
    stored_article = client.get(f"/articles/{aid}").json()
    stored_article["image"] = ["images/nested-image.jpg"]
    updated = client.put(f"/articles/{aid}", json=stored_article)
    assert updated.status_code == 200
    storage.mkdirs(f"/articles/article{aid}/images")
    storage.put(f"/articles/article{aid}/images/nested-image.jpg", nested)
    nested_download = client.get(f"/articles/{aid}/contents/images/nested-image.jpg")
    assert nested_download.status_code == 200
    assert nested_download.content == nested
    monitoring = client.get("/admin/monitoring/databases")
    assert monitoring.status_code == 200
    assert monitoring.json()["science_article_replica"]["consistent"] is True
    assert all(item["status"] == "ok" for item in monitoring.json()["dbms"])


def testGlobalBeReadCountsLogicalArticlesAndExposesPhysicalRows(client):
    before = client.get("/be-read?limit=100").json()
    science_id, technology_id = f"be-read-science-{uuid.uuid4().hex[:8]}", f"be-read-tech-{uuid.uuid4().hex[:8]}"
    values = {"timestamp": "1506332297000", "read_num": 1, "read_uid_list": ["synthetic"], "comment_num": 0, "comment_uid_list": [], "agree_num": 0, "agree_uid_list": [], "share_num": 0, "share_uid_list": []}
    science_article = Article(id=f"article:{science_id}", timestamp="1506332297000", aid=science_id, title="Synthetic science", category="science")
    technology_article = Article(id=f"article:{technology_id}", timestamp="1506332297000", aid=technology_id, title="Synthetic technology", category="technology")
    with openSession(DatabaseFragment.DBMS1) as session, session.begin():
        session.add(science_article)
        session.add(BeRead(id=f"br:{science_id}", aid=science_id, **values))
    with openSession(DatabaseFragment.DBMS2) as session, session.begin():
        session.add_all((Article(id=f"article:{science_id}", timestamp="1506332297000", aid=science_id, title="Synthetic science", category="science"), technology_article))
        session.add_all((BeRead(id=f"br:{science_id}", aid=science_id, **values), BeRead(id=f"br:{technology_id}", aid=technology_id, **values)))
    with openSession(DatabaseFragment.DBMS1) as first, openSession(DatabaseFragment.DBMS2) as second:
        assert first.query(BeRead).filter(BeRead.aid == science_id).count() == 1
        assert second.query(BeRead).filter(BeRead.aid.in_((science_id, technology_id))).count() == 2
    after = client.get("/be-read?limit=100").json()
    assert after["total"] == before["total"] + 2
    assert after["physical_total"] == before["physical_total"] + 3
    assert {item["aid"] for item in after["items"]} >= {science_id, technology_id}


def testCourseGeneratorSqlLoadIsStreamingAndIdempotent(client, tmp_path: Path):
    dataset = tmp_path / "generator"
    article_dir = dataset / "articles" / "article1"
    article_dir.mkdir(parents=True)
    (article_dir / "text_a1.txt").write_text("synthetic generated article text", encoding="utf-8")
    (article_dir / "image_a1_0.jpg").write_bytes(b"synthetic image")
    user_uid = "bulk-course-user"
    generated = {
        "user.sql": ("user", [('1506328859000', 'u1', user_uid, "Synthetic user", "female", "demo@example.test", "123", "dept1", "grade1", "en", "Beijing", "role1", "tags1", "10")]),
        "article.sql": ("article", [('1506000000000', 'a1', '1', "Synthetic article", "science", "synthetic abstract", "tags1", "author1", "en", "text_a1.txt", "image_a1_0.jpg,", "")]),
        "user_read.sql": ("user_read", [('1506332297000', 'r1', user_uid, '1', '40', '1', '1', '0', "comment with, comma")]),
    }
    for filename, (table, rows) in generated.items():
        lines = [f"DROP TABLE IF EXISTS `{table}`;", f"INSERT INTO `{table}` VALUES"]
        lines.extend("  (" + ", ".join(json.dumps(value) for value in row) + ")" + (";" if index == len(rows) - 1 else ",") for index, row in enumerate(rows))
        lines.append("UNLOCK TABLES;")
        (dataset / filename).write_text("\n".join(lines) + "\n", encoding="utf-8")
    first = loadGeneratedDataset(dataset, batch_size=1)
    second = loadGeneratedDataset(dataset, batch_size=1)
    assert first["errors"] == second["errors"] == []
    assert first["rows_read"] == second["rows_read"] == {"users": 1, "articles": 1, "reads": 1}
    assert first["rows_written"] == {"users": 1, "articles": 1, "reads": 1}
    assert second["rows_written"] == {}
    assert first["rows_skipped"] == 0 and second["rows_skipped"] == 3
    assert first["replicated_rows"] == second["replicated_rows"] == 1
    assert first["files_uploaded"] == 2 and second["files_uploaded"] == 0
    assert second["files_skipped"] == 2
    assert storage.read("/articles/article1/text_a1.txt") == b"synthetic generated article text"
    with openSession(DatabaseFragment.DBMS1) as session:
        assert session.scalar(select(User).where(User.uid == user_uid)) is not None
        reservation = session.get(UserUidRegistry, user_uid)
        assert reservation.region == "Beijing"
        assert session.scalar(select(Read).where(Read.uid == user_uid)) is not None


def testStandbyExpansionRetirementAndInterDcMigration(client):
    standby = client.get("/admin/monitoring/databases/standby")
    assert standby.status_code == 200
    assert all(item["status"] == "configured" and item["io_running"] == "Yes" and item["sql_running"] == "Yes" for item in standby.json())
    expanded = client.post("/admin/monitoring/databases/expand")
    assert expanded.status_code == 200
    assert expanded.json()["role"] == "SCIENCE_REPLICA"
    preview = client.post("/admin/monitoring/databases/DBMS3/retire", json={"dry_run": True})
    assert preview.status_code == 200
    assert preview.json()["safe_to_retire"] is True
    assert preview.json()["server_or_volume_deleted"] is False
    rejected = client.post("/admin/monitoring/databases/DBMS1/retire", json={"dry_run": False})
    assert rejected.status_code == 422

    started = client.post("/admin/migrations/interdc")
    assert started.status_code == 202
    operation_id = started.json()["operation_id"]
    for _ in range(120):
        state = client.get(f"/admin/migrations/interdc/{operation_id}")
        assert state.status_code == 200
        if state.json()["status"] in {"completed", "failed"}:
            break
        time.sleep(1)
    assert state.json()["status"] == "completed", state.json()
    assert state.json()["source_preserved"] is True
    assert state.json()["routing_switched"] is False


def test_concurrent_article_creation_assigns_one_id_per_article(client):
    barrier = Barrier(6)

    def create(index):
        category = "science" if index % 2 else "technology"
        barrier.wait(timeout=10)
        response = client.post("/articles", json={"title": f"Automatic ID {index}", "category": category})
        assert response.status_code == 201
        return response.json()

    with ThreadPoolExecutor(max_workers=6) as pool:
        articles = list(pool.map(create, range(6)))
    assert len({row["aid"] for row in articles}) == 6
    for row in articles:
        assert row["aid"].isdecimal()
        for fragment in DatabaseFragment:
            with openSession(fragment) as session:
                copy = session.get(Article, row["aid"])
                if fragment in articleFragments(row["category"]):
                    assert copy is not None
                    assert (copy.title, copy.timestamp) == (row["title"], row["timestamp"])
                else:
                    assert copy is None
    duplicate = {"title": "Duplicate", "category": "science", "aid": articles[0]["aid"]}
    assert client.post("/articles", json=duplicate).status_code == 409
    edited = {**articles[1], "title": "Updated title"}
    assert client.put(f"/articles/{edited['aid']}", json=edited).json()["aid"] == edited["aid"]


def test_dbms3_replica_lifecycle(client):
    from backend.db.connection import getExpansionEngine

    base = "/admin/monitoring/databases"
    suffix = uuid.uuid4().hex[:10]
    initially_active = client.get(f"{base}/DBMS3").json()["active"]
    first = {"title": "Science replica", "category": "science", "aid": f"s-{suffix}", "articleTags": "example"}
    other = {"title": "Technology", "category": "technology", "aid": f"t-{suffix}"}
    assert client.post("/articles", json=first).status_code == 201
    assert client.post("/articles", json=other).status_code == 201
    added = client.post(f"{base}/expand")
    assert added.status_code == 200, added.json()
    assert client.get(f"{base}/DBMS3").json()["available"]
    later = client.post("/articles", json={"title": "New science", "category": "science"}).json()
    assert client.put(f"/articles/{later['aid']}", json={**later, "title": "Updated science"}).status_code == 200
    user = client.post("/catalog/users", json={"name": "Replica test", "region": "Beijing"}).json()
    assert client.post("/reads", json={"uid": user["uid"], "aid": later["aid"]}).status_code == 201
    assert client.post("/admin/derived/be-read/rebuild").status_code == 200
    with getExpansionEngine().connect() as replica:
        assert replica.scalar(select(Article.title).where(Article.aid == later["aid"])) == "Updated science"
        assert replica.scalar(select(Article.title).where(Article.aid == other["aid"])) is None
        assert replica.scalar(select(BeRead.read_num).where(BeRead.aid == later["aid"])) == 1
    with getExpansionEngine().begin() as replica:
        replica.execute(Article.__table__.update().where(Article.aid == first["aid"]).values(title="Synthetic drift"))
    assert client.post(f"{base}/DBMS3/retire", json={"dry_run": False}).status_code == 422
    assert client.get(f"{base}/DBMS3").json()["sync_failed"]
    assert client.post(f"{base}/DBMS3/replicate").status_code == 200
    assert client.post(f"{base}/DBMS3/retire", json={"dry_run": True}).json()["safe_to_retire"]
    assert client.get(f"{base}/DBMS3").json()["active"]
    assert client.post(f"{base}/DBMS3/retire", json={"dry_run": False}).json()["state"] == "RETIRED"
    assert not client.get(f"{base}/DBMS3").json()["active"]
    assert client.post(f"{base}/DBMS3/replicate").status_code != 200
    with getExpansionEngine().connect() as replica:
        assert replica.scalar(select(Article.title).where(Article.aid == first["aid"])) == first["title"]
    if initially_active:
        assert client.post(f"{base}/expand").status_code == 200
