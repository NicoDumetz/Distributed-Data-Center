from collections import defaultdict
from backend.db.course_models import Article, BeRead
from backend.db.sharding import DatabaseFragment, articleFragments, beReadFragments, popularRankFragment, readFragment, selectUserFragment
from backend.services.course_catalog import aggregateReadRecord, beReadTotals, topPopularAids


def test_courseFragmentAndReplicaRules():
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


def testCoursePlacementRejectsUnspecifiedKeys():
    try:
        selectUserFragment("Shanghai")
    except ValueError:
        pass
    else:
        raise AssertionError("Unspecified regions must not be assigned to a fragment")
    try:
        articleFragments("technology-news")
    except ValueError:
        pass
    else:
        raise AssertionError("Unspecified categories must not be assigned to a fragment")


def testBeReadAggregationAndPopularityOrdering():
    aggregates = defaultdict(lambda: {"read_count": 0, "read": set(), "comment_count": 0, "comment": set(), "agree_count": 0, "agree": set(), "share_count": 0, "share": set()})
    aggregateReadRecord(aggregates, "u1", "a1", True, True, False)
    aggregateReadRecord(aggregates, "u2", "a1", False, True, True)
    aggregateReadRecord(aggregates, "u1", "a1", False, False, False)
    aggregateReadRecord(aggregates, "u3", "a2", False, False, False)
    assert aggregates["a1"] == {"read_count": 3, "read": {"u1", "u2"}, "comment_count": 1, "comment": {"u1"}, "agree_count": 2, "agree": {"u1", "u2"}, "share_count": 1, "share": {"u2"}}
    assert topPopularAids({"a2": 4, "a1": 4, "a3": 9, "a4": 1}) == ["a3", "a1", "a2", "a4"]


def testArticleReplicasUseAidAsStableKey():
    assert [column.name for column in Article.__table__.primary_key.columns] == ["aid"]
    assert [column.name for column in BeRead.__table__.primary_key.columns] == ["id"]
    assert any({column.name for column in constraint.columns} == {"aid"} for constraint in BeRead.__table__.constraints if constraint.__class__.__name__ == "UniqueConstraint")


def testBeReadTotalsDistinguishPhysicalReplicasFromLogicalArticles():
    counts = {("science", DatabaseFragment.DBMS1): 3, ("science", DatabaseFragment.DBMS2): 3, ("technology", DatabaseFragment.DBMS2): 2}
    logical, physical = beReadTotals(counts)
    assert (logical, physical) == (5, 8)
    assert counts[("science", DatabaseFragment.DBMS1)] == 3
    assert counts[("science", DatabaseFragment.DBMS2)] == 3
    assert counts[("technology", DatabaseFragment.DBMS2)] == 2
