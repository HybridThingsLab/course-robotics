"""Starts everything in one terminal: the simulator (if chosen in config.json), robot control
(control/main.py) and robot data (data/main.py).

    python Python/robot.py                              dry run
    python Python/robot.py --driverobot                 drive the robot chosen in config.json
    python Python/robot.py --driverobot --ip 192.168.0.10   drive this robot instead

The settings come from config.json in the project folder. With "simulation": "yes" the
simulator is started first (see simulator.py), and both programs use it. --ip uses the robot
at this address instead, without the simulator.

Control and data are two processes, so that sending data never delays the control loop.
Their output is shown with a [control] or [data] prefix. Ctrl+C stops both: control stops the
robot and disconnects. If the connection to the robot is lost, control ends (exit code 3) and
is started again as soon as the robot answers. It is then locked until it receives a /stop.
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
    parser = argparse.ArgumentParser(description="Start robot control and robot data together")
    parser.add_argument("--ip", help="use the robot at this IP address instead of the one chosen in config.json")
    parser.add_argument("--driverobot", action="store_true",
                        help="actually move the robot (without it: dry run)")
    parser.add_argument("--log", choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"], default="INFO")
    parser.add_argument("--showrate", action="store_true",
                        help="show how many times per second the control loop runs "
                             "(also: show_rate in config.json)")
    parser.add_argument("--recreate", action="store_true",
                        help="delete the simulator and create it new (programs saved in it are lost)")
    parser.add_argument("--nodata", action="store_true", help="start only robot control")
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
    """True if robot control can receive on its OSC port (nothing else is listening)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        try:
            sock.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


RESTART = 3  # robot control's exit code when the connection to the robot was lost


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

    controlArgs = (common + (["--driverobot"] if options.driverobot else [])
                   + (["--showrate"] if options.showrate else []))
    control = start("control", "control", controlArgs)
    data = None if options.nodata else start("data", "data", common)
    processes = [p for p in (control, data) if p]

    interrupted = False
    dataReported = False
    try:
        while True:
            # Control is the one that matters: when it ends, everything ends. If only
            # data ends, robot control keeps running.
            while control[0].poll() is None:
                try:
                    control[0].wait(timeout=0.5)
                except subprocess.TimeoutExpired:
                    pass
                if (data and data[0].poll() is not None and control[0].poll() is None
                        and not dataReported):
                    print(f"[robot] Robot data ended (code {data[0].returncode}) - "
                          "robot control keeps running, but no robot data is sent", flush=True)
                    dataReported = True
            if control[0].returncode != RESTART:
                break

            # Connection to the robot lost: start robot control again when the robot is back.
            control[1].join(timeout=1)
            print(f"[robot] Waiting for the robot at {ip} to answer again (Ctrl+C to quit) ...", flush=True)
            while not robotAnswers(ip):
                time.sleep(2)
            time.sleep(2)  # give the controller a moment after it comes back
            print("[robot] The robot answers again - starting robot control (locked until /stop)", flush=True)
            # locked: a patch that still sends must not move the robot right away
            control = start("control", "control", controlArgs + ["--locked"])
            processes = [p for p in (control, data) if p]
    except KeyboardInterrupt:
        # Ctrl+C in the terminal reaches the scripts too and they stop themselves.
        # A second signal could cut control's cleanup short, so don't send one.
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

    if control[0].returncode and not interrupted:
        print(f"[robot] Robot control ended with an error (code {control[0].returncode})", flush=True)
    return control[0].returncode or 0


if __name__ == "__main__":
    sys.exit(main())
