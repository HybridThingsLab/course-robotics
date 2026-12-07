"""Starts the simulator (if chosen in config.json), RTDE_OSC_write and RTDE_OSC_read, in one
terminal.

    python Python/robot.py                              dry run
    python Python/robot.py --driverobot                 drive the robot set in config.json
    python Python/robot.py --driverobot --ip 192.168.0.10   drive this robot instead

The settings come from config.json in the project folder. With "simulation": "yes" the
simulator is started first (see simulator.py), and both scripts use it. --ip uses the robot
at this address instead, without the simulator. Their output is shown with a [write] or [read] prefix. Ctrl+C stops
both: the writer stops the robot and disconnects.
If the connection to the robot is lost, the writer ends (exit code 3) and is started
again as soon as the robot answers. It is then locked until it receives a /stop.
"""
import argparse
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import settings
import simulator

HERE = Path(__file__).resolve().parent


def parseArgs():
    parser = argparse.ArgumentParser(description="Start RTDE_OSC_write and RTDE_OSC_read together")
    parser.add_argument("--ip", help="use the robot at this IP address instead of the one chosen in config.json")
    parser.add_argument("--driverobot", action="store_true",
                        help="actually move the robot (without it: dry run)")
    parser.add_argument("--log", choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"], default="INFO")
    parser.add_argument("--showrate", action="store_true",
                        help="show how many times per second the control loop of RTDE_OSC_write runs "
                             "(also: show_rate in config.json)")
    parser.add_argument("--recreate", action="store_true",
                        help="delete the simulator and create it new (programs saved in it are lost)")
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


RESTART = 3  # RTDE_OSC_write's exit code when the connection to the robot was lost


def robotAnswers(ip, port=30004):
    """True if the robot accepts a connection on its RTDE port."""
    try:
        with socket.create_connection((ip, port), timeout=1):
            return True
    except OSError:
        return False


def main():
    options = parseArgs()
    config = settings.load()  # stops here if something is wrong in config.json
    ip, source = (options.ip, "from --ip") if options.ip else (config["robot_ip"], "from config.json")
    common = ["--ip", ip, "--log", options.log]

    if not oscPortFree():
        print("[robot] Port 10001 is already in use: robot control is probably still running,\n"
              "[robot] e.g. in another Terminal window. Stop it there with Ctrl+C (or close that\n"
              "[robot] window) and start again.", flush=True)
        return 1

    simulation = config["simulation"] and not options.ip
    if options.recreate and not simulation:
        print('[robot] --recreate needs "simulation": "yes" in config.json (and no --ip).', flush=True)
        return 1
    if simulation:
        try:
            simulator.start(options.recreate)
        except KeyboardInterrupt:
            print("\n[robot] Cancelled. A simulator that was started keeps running.", flush=True)
            return 0
        print(f"[robot] SIMULATION: robot control uses the simulator ({ip})", flush=True)
    else:
        print(f"[robot] REAL ROBOT at {ip} ({source})", flush=True)
    if options.driverobot:
        print("[robot] The robot WILL move on OSC commands. Stop with Ctrl+C.", flush=True)
    else:
        print("[robot] Dry run: the robot does not move (add --driverobot to move it).", flush=True)
    print("[robot] OSC: commands to port 10001, feedback on 10000, robot data on 10002.", flush=True)

    writerArgs = (common + (["--driverobot"] if options.driverobot else [])
                  + (["--showrate"] if options.showrate else []))
    writer = start("write", "RTDE_OSC_write/src", writerArgs)
    reader = None if options.noread else start("read", "RTDE_OSC_read/src", common)
    processes = [p for p in (writer, reader) if p]

    interrupted = False
    readerReported = False
    try:
        while True:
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
            if writer[0].returncode != RESTART:
                break

            # Connection to the robot lost: start robot control again when the robot is back.
            writer[1].join(timeout=1)
            print(f"[robot] Waiting for the robot at {ip} to answer again (Ctrl+C to quit) ...", flush=True)
            while not robotAnswers(ip):
                time.sleep(2)
            time.sleep(2)  # give the controller a moment after it comes back
            print("[robot] The robot answers again - starting robot control (locked until /stop)", flush=True)
            # locked: a patch that still sends must not move the robot right away
            writer = start("write", "RTDE_OSC_write/src", writerArgs + ["--locked"])
            processes = [p for p in (writer, reader) if p]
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
