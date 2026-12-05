# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : test_audit.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

from backend.services.audit import recordAudit


def test_auditDetailsExcludeSecrets(monkeypatch):
    saved = {}

    class FakeSession:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def begin(self):
            return self

    def fakeInsert(_session, _user_id, _action, _target_type, _target_id, _result, details):
        saved.update(details)

    monkeypatch.setattr("backend.services.audit.openGlobalSession", lambda: FakeSession())
    monkeypatch.setattr("backend.services.audit.insertAudit", fakeInsert)
    assert recordAudit(7, "auth.login", "user", "hashed", "SUCCESS", {"method": "POST", "password": "do-not-save", "token": "do-not-save"})
    assert saved == {"method": "POST"}
    assert recordAudit(7, "study.import", "study", "hashed", "SUCCESS", {"imported_count": 2, "patient_code": "do-not-save", "hdfs_path": "/do-not-save"})
    assert saved == {"method": "POST", "imported_count": 2}
