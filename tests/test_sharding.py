# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : test_sharding.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

from backend.db.sharding import DatabaseFragment, selectPatientFragment


def test_patientFragmentIsStableAndNormalized():
    fragment = selectPatientFragment("  HOSPITAL-A ", "patient-42")
    assert fragment is selectPatientFragment("HOSPITAL-A", "patient-42")
    assert fragment is selectPatientFragment("HOSPITAL-A", "patient-42")
    assert set(DatabaseFragment) == {DatabaseFragment.DBMS1, DatabaseFragment.DBMS2}
