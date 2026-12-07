# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : test_inter_dc_migration_store.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Monday December 07 2026
#
# ===========================================================================

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from backend.db.models import MigrationOperation
from backend.services import inter_dc_migration as migration


def createMigrationTable(engine):
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE migration_operations (operation_id VARCHAR(36) PRIMARY KEY, source_data_center VARCHAR(64) NOT NULL, destination_data_center VARCHAR(64) NOT NULL, status VARCHAR(16) NOT NULL, stage VARCHAR(255) NOT NULL, progress JSON NOT NULL, active_slot INTEGER UNIQUE, lease_owner VARCHAR(36), lease_until DATETIME, started_at DATETIME NOT NULL, updated_at DATETIME NOT NULL, completed_at DATETIME, error_type VARCHAR(128), error_message VARCHAR(512))"))


def testOperationStateIsVisibleAcrossIndependentSessionsAndServiceReload(monkeypatch, tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'migration-state.sqlite'}")
    createMigrationTable(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)

    @contextmanager
    def openIsolatedSession():
        with sessions() as session:
            yield session

    monkeypatch.setattr(migration, "openGlobalSession", openIsolatedSession)
    with openIsolatedSession() as session, session.begin():
        now = datetime.now(timezone.utc)
        session.add(MigrationOperation(operation_id="op-1", source_data_center="dc1", destination_data_center="dc2", status="running", stage="copying articles", progress={"tables": [{"table": "articles"}]}, active_slot=1, lease_owner="worker-a", lease_until=now + timedelta(minutes=5), started_at=now, updated_at=now))
    token = migration._lease_owner.set("worker-a")
    migration.updateMigration("op-1", status="running", stage="copying articles", rows_copied=1)
    migration.updateMigration("op-1", status="running", stage="copying articles", rows_copied=1)
    migration._lease_owner.reset(token)
    assert migration.getMigration("op-1")["stage"] == "copying articles"

    from importlib import reload

    reloaded = reload(migration)
    monkeypatch.setattr(reloaded, "openGlobalSession", openIsolatedSession)
    result = reloaded.getMigration("op-1")
    assert result["operation_id"] == "op-1"
    assert result["tables"] == [{"table": "articles"}]
    assert result["status"] == "running"


def testPersistentLeaseAllowsOnlyOneWorkerToResume(monkeypatch, tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'migration-lease.sqlite'}")
    createMigrationTable(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)

    @contextmanager
    def openIsolatedSession():
        with sessions() as session:
            yield session

    monkeypatch.setattr(migration, "openGlobalSession", openIsolatedSession)
    with openIsolatedSession() as session, session.begin():
        now = datetime.now(timezone.utc)
        session.add(MigrationOperation(operation_id="op-2", source_data_center="dc1", destination_data_center="dc2", status="running", stage="interrupted", progress={}, active_slot=1, lease_until=now - timedelta(seconds=1), started_at=now, updated_at=now))
    assert migration.claimMigration("op-2", "worker-a") is True
    assert migration.claimMigration("op-2", "worker-b") is False


def testRetryReusesFailedOperationAndKeepsProgress(monkeypatch, tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'migration-retry.sqlite'}")
    createMigrationTable(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)

    @contextmanager
    def openIsolatedSession():
        with sessions() as session:
            yield session

    monkeypatch.setattr(migration, "openGlobalSession", openIsolatedSession)
    now = datetime.now(timezone.utc)
    with openIsolatedSession() as session, session.begin():
        session.add(MigrationOperation(operation_id="op-3", source_data_center="dc1", destination_data_center="dc2", status="failed", stage="partial", progress={"tables": [{"table": "users", "state": "VERIFIED"}]}, started_at=now, updated_at=now))
    with openIsolatedSession() as session, session.begin():
        operation_id = migration.createOrResumeOperation(session)
    resumed = migration.getMigration(operation_id)
    assert operation_id == "op-3"
    assert resumed["status"] == "queued"
    assert resumed["tables"] == [{"table": "users", "state": "VERIFIED"}]
