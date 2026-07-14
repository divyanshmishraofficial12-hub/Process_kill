#!/usr/bin/env python3
"""Interactive high-load process monitor for Kali Linux."""

import argparse
import getpass
import os
import signal
import subprocess
import sys
import time

SAFE_COMMANDS = {
    "systemd",
    "init",
    "sshd",
    "bash",
    "zsh",
    "sh",
    "ps",
    "top",
    "htop",
    "kthreadd",
    "rcu_sched",
    "kworker",
    "Xorg",
    "Xwayland",
    "dbus-daemon",
    "snapd",
}

DEFAULT_CPU_THRESHOLD = 20.0
DEFAULT_MEM_THRESHOLD = 20.0
DEFAULT_MIN_ETIME = 60
DEFAULT_MAX_KILLS = 3
DEFAULT_MAX_CPU_KILL = 80.0
DEFAULT_MAX_MEM_KILL = 80.0


def parse_args():
    parser = argparse.ArgumentParser(
        description="Show high-load background processes and ask before killing them."
    )
    parser.add_argument(
        "--cpu-threshold",
        type=float,
        default=DEFAULT_CPU_THRESHOLD,
        help=f"Flag processes above this CPU%% threshold (default: {DEFAULT_CPU_THRESHOLD}).",
    )
    parser.add_argument(
        "--mem-threshold",
        type=float,
        default=DEFAULT_MEM_THRESHOLD,
        help=f"Flag processes above this MEM%% threshold (default: {DEFAULT_MEM_THRESHOLD}).",
    )
    parser.add_argument(
        "--min-age",
        type=int,
        default=DEFAULT_MIN_ETIME,
        help=f"Ignore processes younger than this many seconds (default: {DEFAULT_MIN_ETIME}).",
    )
    parser.add_argument(
        "--max-kills",
        type=int,
        default=DEFAULT_MAX_KILLS,
        help=f"Maximum number of processes to kill in one run (default: {DEFAULT_MAX_KILLS}).",
    )
    parser.add_argument(
        "--max-cpu-kill",
        type=float,
        default=DEFAULT_MAX_CPU_KILL,
        help=f"Only consider processes at or below this CPU%% as safe candidates (default: {DEFAULT_MAX_CPU_KILL}).",
    )
    parser.add_argument(
        "--max-mem-kill",
        type=float,
        default=DEFAULT_MAX_MEM_KILL,
        help=f"Only consider processes at or below this MEM%% as safe candidates (default: {DEFAULT_MAX_MEM_KILL}).",
    )
    parser.add_argument(
        "--all-users",
        action="store_true",
        help="Inspect processes for all users instead of only the current user.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show candidate processes without killing them.",
    )
    parser.add_argument(
        "--auto-confirm",
        action="store_true",
        help="Kill matching processes without prompting (not recommended for daily use).",
    )
    return parser.parse_args()


def read_process_list():
    ps_cmd = [
        "ps",
        "-eo",
        "pid,uid,user,pcpu,pmem,etimes,tty,stat,comm,args",
        "--no-headers",
    ]
    output = subprocess.check_output(ps_cmd, text=True, stderr=subprocess.DEVNULL)
    processes = []

    for line in output.strip().splitlines():
        parts = line.split(None, 9)
        if len(parts) < 10:
            continue

        pid = int(parts[0])
        uid = int(parts[1])
        user = parts[2]
        cpu = float(parts[3])
        mem = float(parts[4])
        etimes = int(parts[5])
        tty = parts[6]
        stat = parts[7]
        comm = parts[8]
        args = parts[9]

        processes.append(
            {
                "pid": pid,
                "uid": uid,
                "user": user,
                "cpu": cpu,
                "mem": mem,
                "etimes": etimes,
                "tty": tty,
                "stat": stat,
                "comm": comm,
                "args": args,
            }
        )

    return processes


def is_essential_process(proc, current_user, all_users):
    if proc["pid"] in {1, os.getpid(), os.getppid()}:
        return True

    if proc["comm"] in SAFE_COMMANDS:
        return True

    if proc["user"] == "root" and not all_users:
        return True

    if proc["tty"] != "?":
        return True

    if proc["user"] == current_user and proc["comm"] in {"ssh", "sudo", "su"}:
        return True

    return False


def candidate_processes(processes, args):
    current_user = getpass.getuser()
    candidates = []

    for proc in processes:
        if not args.all_users and proc["user"] != current_user:
            continue

        if is_essential_process(proc, current_user, args.all_users):
            continue

        if proc["cpu"] >= args.cpu_threshold or proc["mem"] >= args.mem_threshold:
            if proc["etimes"] >= args.min_age:
                if proc["cpu"] <= args.max_cpu_kill and proc["mem"] <= args.max_mem_kill:
                    candidates.append(proc)

    candidates.sort(key=lambda p: (p["cpu"], p["mem"], p["etimes"]), reverse=True)
    return candidates


def process_alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def kill_process(pid):
    try:
        os.kill(pid, signal.SIGTERM)
    except PermissionError:
        return False, "permission denied"
    except ProcessLookupError:
        return False, "process already gone"

    for _ in range(5):
        if not process_alive(pid):
            return True, "terminated gracefully"
        time.sleep(0.6)

    try:
        os.kill(pid, signal.SIGKILL)
    except PermissionError:
        return False, "permission denied"
    except ProcessLookupError:
        return True, "terminated after SIGKILL"

    for _ in range(5):
        if not process_alive(pid):
            return True, "killed with SIGKILL"
        time.sleep(0.4)

    return False, "still alive"


def ask_to_kill(proc, args):
    print("\nPotential workload process:")
    print(f"  PID: {proc['pid']}")
    print(f"  User: {proc['user']}")
    print(f"  CPU: {proc['cpu']:.1f}%")
    print(f"  MEM: {proc['mem']:.1f}%")
    print(f"  Age: {proc['etimes']}s")
    print(f"  Command: {proc['args']}")
    print("  This looks like a background task that may be causing system slowdown.")

    if args.dry_run:
        print("  Dry run enabled. No process will be killed.")
        return False

    if args.auto_confirm:
        print("  Auto-confirm enabled. Killing this process.")
        return True

    choice = input("  Kill it? [y/N]: ").strip().lower()
    return choice in {"y", "yes"}


def main():
    args = parse_args()
    processes = read_process_list()
    candidates = candidate_processes(processes, args)

    if not candidates:
        print("No high-load background candidates found.")
        return

    print("High-load background candidates:")
    for proc in candidates[: args.max_kills]:
        print(
            f"- PID={proc['pid']} USER={proc['user']} CPU={proc['cpu']:.1f}% MEM={proc['mem']:.1f}% ET={proc['etimes']}s CMD={proc['args']}"
        )

    if args.dry_run:
        print("Dry run complete. No processes were killed.")
        return

    killed = 0
    for proc in candidates:
        if killed >= args.max_kills:
            break

        if not ask_to_kill(proc, args):
            print("  Skipped.")
            continue

        success, message = kill_process(proc["pid"])
        print(f"  Result: {message}")
        if success:
            killed += 1

    print(f"Done. Total killed: {killed}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Interrupted by user.")
        sys.exit(1)
