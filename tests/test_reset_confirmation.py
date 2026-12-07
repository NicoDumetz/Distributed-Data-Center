# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : test_reset_confirmation.py
# Project     : Distributed-Data-Center
# Author      : Nicolas Dumetz
#
# Created     : Monday December 07 2026
#
# ===========================================================================

import os
import pty
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "scripts" / "reset-confirmation.sh"


def runConfirmation(args, input_text=None):
    arguments = f" course_db {args}" if args is not None else " course_db"
    return subprocess.run(["bash", "-c", f"source '{HELPER}'; confirmDatabaseReset{arguments}"], input=input_text, capture_output=True, text=True)


def testResetConfirmationRequiresExplicitOptionForPipedInput():
    matching_pipe = runConfirmation("false", "RESET course_db on DBMS1 and DBMS2\n")
    no_option = runConfirmation(None)
    accepted = runConfirmation("true", "ignored\n")
    assert matching_pipe.returncode != 0
    assert no_option.returncode != 0
    assert accepted.returncode == 0
    assert "course_db' on DBMS1 and 'course_db' on DBMS2" in accepted.stdout


def testResetConfirmationAcceptsExactInteractiveTerminalInput():
    master, slave = pty.openpty()
    process = subprocess.Popen(["bash", "-c", f"source '{HELPER}'; confirmDatabaseReset course_db"], stdin=slave, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    os.close(slave)
    os.write(master, b"RESET course_db on DBMS1 and DBMS2\n")
    stdout, stderr = process.communicate(timeout=5)
    os.close(master)
    assert process.returncode == 0, stderr
    assert "Target databases:" in stdout
