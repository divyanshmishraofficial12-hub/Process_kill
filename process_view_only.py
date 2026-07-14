#!/usr/bin/env python3
"""View-only wrapper for the process monitor."""

import os
import subprocess
import sys

SCRIPT = "/home/nakama/Desktop/process_kill/process_auto_killer.py"


def main():
    cmd = [sys.executable, SCRIPT, "--dry-run"]
    try:
        os.execvp(sys.executable, cmd)
    except KeyboardInterrupt:
        sys.exit(1)


if __name__ == "__main__":
    main()
