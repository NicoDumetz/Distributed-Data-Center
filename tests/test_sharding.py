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

from backend.db.sharding import DatabaseFragment, articleFragments, beReadFragments, popularRankFragment, readFragment, selectUserFragment


def test_courseTablePlacementsAreFixed():
    assert selectUserFragment("Beijing") is DatabaseFragment.DBMS1
    assert selectUserFragment("HongKong") is DatabaseFragment.DBMS2
    assert readFragment("Beijing") is DatabaseFragment.DBMS1
    assert readFragment("HongKong") is DatabaseFragment.DBMS2
    assert articleFragments("science") == (DatabaseFragment.DBMS1, DatabaseFragment.DBMS2)
    assert articleFragments("technology") == (DatabaseFragment.DBMS2,)
    assert beReadFragments("science") == (DatabaseFragment.DBMS1, DatabaseFragment.DBMS2)
    assert beReadFragments("technology") == (DatabaseFragment.DBMS2,)
    assert popularRankFragment("daily") is DatabaseFragment.DBMS1
    assert popularRankFragment("weekly") is DatabaseFragment.DBMS2
    assert popularRankFragment("monthly") is DatabaseFragment.DBMS2
    assert set(DatabaseFragment) == {DatabaseFragment.DBMS1, DatabaseFragment.DBMS2}
