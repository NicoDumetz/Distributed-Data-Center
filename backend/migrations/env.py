# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : env.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Saturday December 05 2026
#
# ===========================================================================

from alembic import context
from backend.db.connection import getEngine
import backend.db.course_models as course_models
from backend.db.sharding import DatabaseFragment

target_metadata = course_models.Base.metadata


def runMigrationsOnline() -> None:
    for fragment in DatabaseFragment:
        engine = getEngine(fragment)
        with engine.connect() as connection:
            connection.info["database_fragment"] = fragment.value
            context.configure(connection=connection, target_metadata=target_metadata, version_table="alembic_version")
            with context.begin_transaction():
                context.run_migrations()


if context.is_offline_mode():
    raise RuntimeError("Offline migrations are not supported; connect to both configured MySQL databases")
runMigrationsOnline()
