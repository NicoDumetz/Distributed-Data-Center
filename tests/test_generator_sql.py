import pytest
from backend.core.errors import InvalidRequest, ServiceUnavailable
from backend.services import bulk_loader
from backend.services.bulk_loader import normalizeGeneratorRow, readGeneratorSql, splitImageNames
from types import SimpleNamespace


def testGeneratorSqlReaderParsesQuotedCommasAndIgnoresDdl(tmp_path):
    source = tmp_path / "user_read.sql"
    source.write_text('DROP TABLE IF EXISTS `user_read`;\nCREATE TABLE `user_read` (...);\nINSERT INTO `user_read` VALUES\n  ("1506332297000", "r1", "12", "7", "40", "1", "0", "1", "comment, with commas"),\n  ("1506332297001", "r2", "13", "8", "2", "0", "1", "0", "");\nUNLOCK TABLES;\n', encoding="utf-8")
    rows = list(readGeneratorSql(source, "user_read", ("timestamp", "id", "uid", "aid", "readTimeLength", "agreeOrNot", "commentOrNot", "shareOrNot", "commentDetail")))
    assert rows[0][1]["commentDetail"] == "comment, with commas"
    assert rows[1][1]["id"] == "r2"


def testGeneratorRowsNormalizeSourceConventions():
    user = normalizeGeneratorRow("users", {"id": "u1", "timestamp": "1506328859000", "uid": "1", "name": "user1", "gender": "female", "email": "e1", "phone": "p1", "dept": "d1", "grade": "g1", "language": "zh", "region": "Hong Kong", "role": "r1", "preferTags": "tags4", "obtainedCredits": "9"}, {})
    assert user["region"] == "HongKong"
    assert user["id"] == "u1" and user["timestamp"] == "1506328859000"
    article = normalizeGeneratorRow("articles", {"id": "a1", "timestamp": "1506000000000", "aid": "1", "title": "title1", "category": "science", "abstract": "abstract", "articleTags": "tags3", "authors": "author2", "language": "en", "text": "text_a1.txt", "image": "image_a1_0.jpg,image_a1_1.jpg,", "video": ""}, {})
    assert article["image"] == ["image_a1_0.jpg", "image_a1_1.jpg"]
    assert article["article_tags"] == "tags3" and article["video"] is None
    read = normalizeGeneratorRow("reads", {"timestamp": "1506332297000", "id": "r1", "uid": "1", "aid": "1", "readTimeLength": "40", "agreeOrNot": "1", "commentOrNot": "0", "shareOrNot": "1", "commentDetail": "hello, world"}, {"1": "Beijing"})
    assert read["aggree_or_not"] is True and read["comment_or_not"] is False and read["share_or_not"] is True
    assert read["comment_detail"] == "hello, world"


def testGeneratorImagesAndReadReferencesAreValidated():
    assert splitImageNames("image_a1_0.jpg,") == ["image_a1_0.jpg"]
    with pytest.raises(InvalidRequest):
        splitImageNames("image.jpg,image.jpg,")
    with pytest.raises(InvalidRequest):
        normalizeGeneratorRow("reads", {"timestamp": "1", "id": "r1", "uid": "missing", "aid": "1", "readTimeLength": "1", "agreeOrNot": "0", "commentOrNot": "0", "shareOrNot": "0", "commentDetail": ""}, {})


def testGeneratorArticleFilesAreBoundedAndIdempotent(tmp_path, monkeypatch):
    article_dir = tmp_path / "articles" / "article1"
    article_dir.mkdir(parents=True)
    source = article_dir / "text_a1.txt"
    source.write_bytes(b"synthetic article content")
    files, index = {}, {}
    monkeypatch.setattr(bulk_loader.storage, "mkdirs", lambda _path: None)
    monkeypatch.setattr(bulk_loader.storage, "exists", lambda path: path in files)
    monkeypatch.setattr(bulk_loader.storage, "fileLength", lambda path: len(files[path]))
    monkeypatch.setattr(bulk_loader.storage, "fileChecksum", lambda path: {"algorithm": "MD5-of-0MD5-of-512CRC32C", "bytes": str(hash(files[path]))})
    monkeypatch.setattr(bulk_loader.storage, "put", lambda path, content: files.__setitem__(path, content))
    monkeypatch.setattr(bulk_loader, "getHdfsChecksum", lambda path: index.get(path))
    monkeypatch.setattr(bulk_loader, "saveHdfsChecksum", lambda path, source_sha256, file_length, checksum: index.__setitem__(path, SimpleNamespace(source_sha256=source_sha256, file_length=file_length, hdfs_checksum_algorithm=checksum["algorithm"], hdfs_checksum_bytes=checksum["bytes"])))
    monkeypatch.setattr(bulk_loader.storage, "read", lambda _path: pytest.fail("An unchanged HDFS file must not be downloaded"))
    assert bulk_loader.uploadArticleFile(tmp_path, "1", "text_a1.txt", 100) == "UPLOADED"
    assert bulk_loader.uploadArticleFile(tmp_path, "1", "text_a1.txt", 100) == "SKIPPED"
    assert files["/articles/article1/text_a1.txt"] == b"synthetic article content"
    with pytest.raises(InvalidRequest):
        bulk_loader.uploadArticleFile(tmp_path, "../escape", "text_a1.txt", 100)
    with pytest.raises(InvalidRequest):
        bulk_loader.uploadArticleFile(tmp_path, "1", "text_a1.txt", 1)


def testPreExistingSameLengthFileWithoutChecksumBaselineIsRewritten(tmp_path, monkeypatch):
    article_dir = tmp_path / "articles" / "article2"
    article_dir.mkdir(parents=True)
    source = article_dir / "text_a2.txt"
    source.write_bytes(b"new content")
    files = {"/articles/article2/text_a2.txt": b"old content"}
    checksums = {}
    monkeypatch.setattr(bulk_loader.storage, "exists", lambda path: path in files)
    monkeypatch.setattr(bulk_loader.storage, "fileLength", lambda path: len(files[path]))
    monkeypatch.setattr(bulk_loader.storage, "fileChecksum", lambda path: {"algorithm": "hadoop-crc", "bytes": str(len(files[path]))})
    monkeypatch.setattr(bulk_loader.storage, "mkdirs", lambda _path: None)
    monkeypatch.setattr(bulk_loader.storage, "put", lambda path, data: files.__setitem__(path, data))
    monkeypatch.setattr(bulk_loader, "getHdfsChecksum", lambda path: checksums.get(path))
    monkeypatch.setattr(bulk_loader, "saveHdfsChecksum", lambda path, digest, length, checksum: checksums.__setitem__(path, (digest, length, checksum)))
    assert bulk_loader.uploadArticleFile(tmp_path, "2", "text_a2.txt", 100) == "UPLOADED"
    assert files["/articles/article2/text_a2.txt"] == b"new content"


def testSafeModeWaitAndRetryBackoff(tmp_path, monkeypatch):
    attempts = []
    states = iter((True, True, False))
    storage = bulk_loader.storage
    monkeypatch.setattr(storage, "isSafeMode", lambda: next(states))
    monkeypatch.setattr("backend.storage.webhdfs.time.sleep", lambda _seconds: None)
    storage.waitForSafeModeExit(timeout_seconds=1)
    monkeypatch.setattr(bulk_loader, "loadSettings", lambda: SimpleNamespace(hdfs_retry_attempts=3, hdfs_retry_backoff_seconds=0.25))
    monkeypatch.setattr(bulk_loader.time, "sleep", lambda delay: attempts.append(delay))
    calls = []
    def transient():
        calls.append(1)
        if len(calls) < 3:
            raise ServiceUnavailable("transient")
        return "ok"
    assert bulk_loader.retryHdfs(transient) == "ok"
    assert attempts == [0.25, 0.5]
    with pytest.raises(ServiceUnavailable, match="transient"):
        bulk_loader.retryHdfs(lambda: (_ for _ in ()).throw(ServiceUnavailable("transient")))


def testBulkLoadStopsBeforeReadingOrWritingIfSafeModeDoesNotExit(tmp_path, monkeypatch):
    monkeypatch.setattr(bulk_loader.storage, "waitForSafeModeExit", lambda: (_ for _ in ()).throw(ServiceUnavailable("safe mode timeout")))
    with pytest.raises(ServiceUnavailable, match="safe mode timeout"):
        bulk_loader.loadGeneratedDataset(tmp_path)
