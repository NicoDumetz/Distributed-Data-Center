# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : test_readiness.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

from backend.core.config import loadSettings
from backend.db.sharding import DatabaseFragment
from backend.services import health


def test_readinessReportsDependenciesAndUnavailableStatus(monkeypatch):
    monkeypatch.setattr(health, "checkDatabase", lambda fragment: {"status": "ok" if fragment is DatabaseFragment.DBMS1 else "unavailable"})
    monkeypatch.setattr(health.storage, "health", lambda: None)
    monkeypatch.setattr(health.storage, "liveDataNodeCount", lambda: loadSettings().expected_datanodes)
    status_code, result = health.getReadiness()
    assert status_code == 503
    assert result["checks"]["dbms2"]["status"] == "unavailable"
    assert result["checks"]["datanodes"]["status"] == "ok"


def test_readinessDetectsUnavailableHdfs(monkeypatch):
    monkeypatch.setattr(health, "checkDatabase", lambda _fragment: {"status": "ok"})
    monkeypatch.setattr(health.storage, "health", lambda: (_ for _ in ()).throw(RuntimeError("offline")))
    monkeypatch.setattr(health.storage, "liveDataNodeCount", lambda: 2)
    status_code, result = health.getReadiness()
    assert status_code == 503
    assert result["checks"]["webhdfs"]["status"] == "unavailable"
