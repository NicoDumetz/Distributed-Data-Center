# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : pagination.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Saturday December 05 2026
#
# ===========================================================================

from backend.core.errors import InvalidRequest
from backend.schemas.common import Page


def validatePage(offset: int, limit: int) -> None:
    if offset < 0 or offset > 10000 or limit < 1 or limit > 100:
        raise InvalidRequest("offset must be between 0 and 10000 and limit must be between 1 and 100")


def createPage(items: list, total: int, offset: int, limit: int) -> Page:
    return Page(items=items[offset:offset + limit], total=total, offset=offset, limit=limit)
