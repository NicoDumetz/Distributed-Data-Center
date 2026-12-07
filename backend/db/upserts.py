# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : upserts.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Monday December 07 2026
#
# ===========================================================================

from collections.abc import Iterable
from sqlalchemy.dialects.mysql import Insert


def physicalUpdateColumns(model_or_table, fields: Iterable[str]) -> dict[str, object]:
    columns = {column.key: column for column in model_or_table.__table__.columns} if hasattr(model_or_table, "__table__") else {column.key: column for column in model_or_table.columns}
    if hasattr(model_or_table, "__mapper__"):
        columns.update({attribute.key: attribute.columns[0] for attribute in model_or_table.__mapper__.column_attrs})
    return {columns[field].name: columns[field] for field in fields}


def updateOnDuplicate(statement: Insert, model_or_table, fields: Iterable[str]) -> Insert:
    assignments = {name: statement.inserted[name] for name in physicalUpdateColumns(model_or_table, fields)}
    return statement.on_duplicate_key_update(**assignments)
