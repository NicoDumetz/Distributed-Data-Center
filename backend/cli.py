# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : cli.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Sunday December 06 2026
#
# ===========================================================================

import getpass
import os
from pathlib import Path
from pydantic import ValidationError
from backend.core.errors import DuplicateResource
from backend.schemas.users import UserCreate
from backend.services.users import createUser


def createAdmin(from_env: bool = False) -> None:
    username, password = os.getenv("ADMIN_USERNAME", "").strip(), os.getenv("ADMIN_PASSWORD", "")
    if from_env and not (username and password):
        raise SystemExit("Set both ADMIN_USERNAME and ADMIN_PASSWORD in .env first")
    if not from_env:
        username = input("Admin username: ").strip()
        password = getpass.getpass("Admin password (12+ characters): ")
        if password != getpass.getpass("Confirm password: "):
            raise SystemExit("Passwords do not match")
    try:
        createUser(UserCreate(username=username, password=password, role="ADMIN"))
    except DuplicateResource as error:
        raise SystemExit(str(error)) from error
    except ValidationError as error:
        raise SystemExit(f"Invalid admin settings: {error.errors()[0]['msg']}") from error
    print(f"Administrator '{username}' created")


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Distributed Data Center administrative commands")
    commands = parser.add_subparsers(dest="command", required=True)
    admin_parser = commands.add_parser("create-admin", help="Create a technical application administrator")
    admin_parser.add_argument("--from-env", action="store_true", help="Read ADMIN_USERNAME and ADMIN_PASSWORD from .env")
    load_parser = commands.add_parser("load-data", help="Stream the course generator's SQL output and article files into MySQL and HDFS")
    load_parser.add_argument("--generator-dir", type=Path, required=True, help="Directory containing user.sql, article.sql, user_read.sql, and articles/")
    load_parser.add_argument("--batch-size", type=int, default=500)
    load_parser.add_argument("--max-file-bytes", type=int, default=128 * 1024 * 1024)
    args = parser.parse_args()
    if args.command == "create-admin":
        createAdmin(args.from_env)
    elif args.command == "load-data":
        from backend.services.bulk_loader import loadGeneratedDataset

        import json

        print(json.dumps(loadGeneratedDataset(args.generator_dir, args.batch_size, args.max_file_bytes), indent=2))


if __name__ == "__main__":
    main()
