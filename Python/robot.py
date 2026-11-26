"""Starts RTDE_OSC_write and RTDE_OSC_read together, in one terminal.

    python Python/robot.py                              dry run with the simulator
    python Python/robot.py --driverobot                 drive the simulator (127.0.0.1)
    python Python/robot.py --driverobot --ip 192.168.0.10   drive the real robot

Both scripts get the same robot IP. Their output is shown with a [write] or [read]
prefix. Ctrl+C stops both: the writer stops the robot and disconnects.
"""
import argparse
import os
import signal
import socket
import subprocess
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent


def parseArgs():
    parser = argparse.ArgumentParser(description="Start RTDE_OSC_write and RTDE_OSC_read together")
    parser.add_argument("--ip", default="127.0.0.1",
                        help="robot IP address (default: 127.0.0.1, the simulator in Docker)")
    parser.add_argument("--driverobot", action="store_true",
                        help="actually move the robot (without it: dry run)")
    parser.add_argument("--log", choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"], default="INFO")
    parser.add_argument("--showrate", action="store_true",
                        help="show how many times per second the control loop of RTDE_OSC_write runs")
    parser.add_argument("--noread", action="store_true", help="start only RTDE_OSC_write")
    return parser.parse_args()


def start(name, folder, args):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    process = subprocess.Popen(
        [sys.executable, "-u", "main.py", *args],  # -u: show output right away
        cwd=HERE / folder, env=env,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace",
    )

    def show():
        for line in process.stdout:
            print(f"[{name}] {line}", end="", flush=True)

    thread = threading.Thread(target=show, daemon=True)
    thread.start()
    return process, thread


def stop(process):
    """Asks a script to end the way Ctrl+C would, so it can clean up."""
    if process.poll() is not None:
        return
    if os.name == "nt":
        process.terminate()  # Windows can't send Ctrl+C to a single process
    else:
        process.send_signal(signal.SIGINT)


def oscPortFree(port=10001):
    """True if RTDE_OSC_write can receive on its OSC port (nothing else is listening)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        try:
            sock.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def main():
    options = parseArgs()
    common = ["--ip", options.ip, "--log", options.log]

    if not oscPortFree():
        print("[robot] Port 10001 is already in use: robot control is probably still running,\n"
              "[robot] e.g. in another Terminal window. Stop it there with Ctrl+C (or close that\n"
              "[robot] window) and start again.", flush=True)
        return 1

    writer = start("write", "RTDE_OSC_write/src", common + (["--driverobot"] if options.driverobot else [])
                   + (["--showrate"] if options.showrate else []))
    reader = None if options.noread else start("read", "RTDE_OSC_read/src", common)
    processes = [p for p in (writer, reader) if p]

    interrupted = False
    readerReported = False
    try:
        # The writer is the one that matters: when it ends, everything ends. If only the
        # reader ends, robot control keeps running.
        while writer[0].poll() is None:
            try:
                writer[0].wait(timeout=0.5)
            except subprocess.TimeoutExpired:
                pass
            if (reader and reader[0].poll() is not None and writer[0].poll() is None
                    and not readerReported):
                print(f"[robot] RTDE_OSC_read ended (code {reader[0].returncode}) - "
                      "robot control keeps running, but no robot data is sent", flush=True)
                readerReported = True
    except KeyboardInterrupt:
        # Ctrl+C in the terminal reaches the scripts too and they stop themselves.
        # A second signal could cut the writer's cleanup short, so don't send one.
        interrupted = True
    finally:
        if not interrupted:
            for process, _ in processes:
                stop(process)
        for process, thread in processes:
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
            thread.join(timeout=1)

    if writer[0].returncode and not interrupted:
        print(f"[robot] RTDE_OSC_write ended with an error (code {writer[0].returncode})", flush=True)
    return writer[0].returncode or 0


if __name__ == "__main__":
    sys.exit(main())
