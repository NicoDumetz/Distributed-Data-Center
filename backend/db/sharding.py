# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : sharding.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Saturday December 05 2026
#
# ===========================================================================

from enum import Enum


class DatabaseFragment(str, Enum):
    DBMS1 = "dbms1"
    DBMS2 = "dbms2"


def selectUserFragment(region: str) -> DatabaseFragment:
    placements = {"Beijing": DatabaseFragment.DBMS1, "HongKong": DatabaseFragment.DBMS2}
    try:
        return placements[region]
    except KeyError as error:
        raise ValueError("region must be Beijing or HongKong") from error


def articleFragments(category: str) -> tuple[DatabaseFragment, ...]:
    placements = {"science": (DatabaseFragment.DBMS1, DatabaseFragment.DBMS2), "technology": (DatabaseFragment.DBMS2,)}
    try:
        return placements[category]
    except KeyError as error:
        raise ValueError("category must be science or technology") from error


def readFragment(region: str) -> DatabaseFragment:
    return selectUserFragment(region)


def beReadFragments(category: str) -> tuple[DatabaseFragment, ...]:
    return articleFragments(category)


def popularRankFragment(granularity: str) -> DatabaseFragment:
    placements = {"daily": DatabaseFragment.DBMS1, "weekly": DatabaseFragment.DBMS2, "monthly": DatabaseFragment.DBMS2}
    try:
        return placements[granularity]
    except KeyError as error:
        raise ValueError("granularity must be daily, weekly or monthly") from error
