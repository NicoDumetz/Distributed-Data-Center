# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : main.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Friday December 04 2026
#
# ===========================================================================

import os
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

app = FastAPI(title="Distributed Data Center API")
HDFS_WEBHDFS_URL = os.getenv("HDFS_WEBHDFS_URL", "http://localhost:9870").rstrip("/")
HDFS_WEBHDFS_USER = os.getenv("HDFS_WEBHDFS_USER", "hdfs")
HDFS_WEBHDFS_TIMEOUT = float(os.getenv("HDFS_WEBHDFS_TIMEOUT", "3"))


@app.get("/health")
def getHealth() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/hdfs")
def getHdfsHealth() -> dict[str, str]:
    query = urlencode({"op": "GETHOMEDIRECTORY", "user.name": HDFS_WEBHDFS_USER})
    url = f"{HDFS_WEBHDFS_URL}/webhdfs/v1/?{query}"
    try:
        with urlopen(url, timeout=HDFS_WEBHDFS_TIMEOUT):
            return {"status": "ok", "service": "hdfs"}
    except (OSError, ValueError) as error:
        raise HTTPException(status_code=503, detail="HDFS is unavailable") from error
