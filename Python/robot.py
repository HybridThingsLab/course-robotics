"""Starts RTDE_OSC_write and RTDE_OSC_read together, in one terminal.

    python Python/robot.py                              dry run
    python Python/robot.py --driverobot                 drive the robot set in config.json
    python Python/robot.py --driverobot --ip 192.168.0.10   drive this robot instead

The robot IP comes from config.json in the project folder ("robot_ip"; 127.0.0.1 is
the simulator in Docker); --ip overrides it. Both scripts get the same robot IP.
"show_rate": true in config.json (or --showrate) shows how often the control loop runs. Their output is shown with a [write] or [read]
prefix. Ctrl+C stops both: the writer stops the robot and disconnects.
If the connection to the robot is lost, the writer ends (exit code 3) and is started
again as soon as the robot answers. It is then locked until it receives a /stop.
"""
import argparse
import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG = HERE.parent / "config.json"
DEFAULT_IP = "127.0.0.1"


EXAMPLE = f'{{ "robot_ip": "{DEFAULT_IP}", "show_rate": false }}'


def readConfig():
    """The settings from config.json, or None when the file is missing."""
    if not CONFIG.exists():
        return None
    try:
        config = json.loads(CONFIG.read_text(encoding="utf-8"))
        if not isinstance(config, dict):
            raise TypeError("expected { ... }")
    except (ValueError, TypeError) as error:
        sys.exit(f"[robot] config.json can't be read ({error}).\n"
                 f"[robot] It should look like this: {EXAMPLE}")
    return config


def configIP(config):
    """The robot IP from config.json, or the simulator's when the file is missing."""
    if config is None:
        return DEFAULT_IP, "default, no config.json found"
    if "robot_ip" not in config:
        sys.exit(f'[robot] config.json: "robot_ip" is missing.\n'
                 f"[robot] It should look like this: {EXAMPLE}")
    ip = config["robot_ip"]
    if not isinstance(ip, str) or not ip.strip():
        sys.exit('[robot] config.json: "robot_ip" has to be text, e.g. "192.168.0.10"')
    return ip.strip(), "from config.json"


def configShowRate(config):
    """show_rate from config.json: true shows how often the control loop runs. Optional."""
    showRate = (config or {}).get("show_rate", False)
    if not isinstance(showRate, bool):
        sys.exit('[robot] config.json: "show_rate" has to be true or false (without quotes)')
    return showRate


def parseArgs():
    parser = argparse.ArgumentParser(description="Start RTDE_OSC_write and RTDE_OSC_read together")
    parser.add_argument("--ip", help="robot IP address (default: robot_ip in config.json)")
    parser.add_argument("--driverobot", action="store_true",
                        help="actually move the robot (without it: dry run)")
    parser.add_argument("--log", choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"], default="INFO")
    parser.add_argument("--showrate", action="store_true",
                        help="show how many times per second the control loop of RTDE_OSC_write runs "
                             "(also: show_rate in config.json)")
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
    config = readConfig()
    ip, source = (options.ip, "from --ip") if options.ip else configIP(config)
    showRate = options.showrate or configShowRate(config)
    common = ["--ip", ip, "--log", options.log]

    if not oscPortFree():
        print("[robot] Port 10001 is already in use: robot control is probably still running,\n"
              "[robot] e.g. in another Terminal window. Stop it there with Ctrl+C (or close that\n"
              "[robot] window) and start again.", flush=True)
        return 1

    simulator = " = the simulator in Docker" if ip == DEFAULT_IP else ""
    print(f"[robot] Robot IP: {ip} ({source}{simulator})", flush=True)
    if options.driverobot:
        print("[robot] The robot WILL move on OSC commands. Stop with Ctrl+C.", flush=True)
    else:
        print("[robot] Dry run: the robot does not move (add --driverobot to move it).", flush=True)
    print("[robot] OSC: commands to port 10001, feedback on 10000, robot data on 10002.", flush=True)
    if showRate:
        print("[robot] Showing how often the control loop runs, once per second.", flush=True)

    writerArgs = (common + (["--driverobot"] if options.driverobot else [])
                  + (["--showrate"] if showRate else []))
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
