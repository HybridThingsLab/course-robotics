"""Starts the Universal Robots simulator (URSim) in Docker and opens PolyScope in the browser.

    python Python/simulator.py              start (or create) the simulator
    python Python/simulator.py --recreate   delete the simulator container and create it new

Steps: starts Docker Desktop if needed, creates the container "ursim" the first time
(downloads about 2 GB) or starts it, waits until PolyScope has started and opens it in
the browser. The robot is NOT switched on: do that in PolyScope, as on the real robot.
Press Enter to stop the simulator again; close the window instead to keep it running.

Only standard Python: no packages needed.
"""
import argparse
import os
import shutil
import socket
import subprocess
import sys
import time
import webbrowser

CONTAINER = "ursim"
IMAGE = "universalrobots/ursim_e-series:5.20"  # PolyScope 5.20, the tested version
PORTS = ["2222", "29999", "30001-30004", "5900", "6080"]
BROWSER_URL = "http://127.0.0.1:6080/vnc.html?autoconnect=true&resize=scale"
DASHBOARD = ("127.0.0.1", 29999)


def say(text=""):
    print(text, flush=True)


def fail(text):
    say(f"\nStopped: {text}")
    sys.exit(1)


def docker(*args, quiet=True):
    return subprocess.run(["docker", *args], capture_output=quiet, text=True)


# --- Docker ---------------------------------------------------------------------------

def ensureDocker():
    if not shutil.which("docker"):
        fail("Docker is not installed. Install Docker Desktop: https://docs.docker.com/desktop/")
    if docker("info").returncode == 0:
        return
    say("Starting Docker Desktop ...")
    if sys.platform == "darwin":
        subprocess.run(["open", "-a", "Docker"])
    elif os.name == "nt":
        exe = os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"),
                           "Docker", "Docker", "Docker Desktop.exe")
        if os.path.exists(exe):
            subprocess.Popen([exe])
    deadline = time.monotonic() + 180
    while docker("info").returncode != 0:
        if time.monotonic() > deadline:
            fail("Docker does not respond. Start Docker Desktop by hand and run this again.")
        time.sleep(3)
    say("Docker is running.")


def containerState():
    """'running', 'stopped' or None when there is no container."""
    result = docker("inspect", "-f", "{{.State.Running}}", CONTAINER)
    if result.returncode != 0:
        return None
    return "running" if result.stdout.strip() == "true" else "stopped"


def createContainer(model):
    if docker("image", "inspect", IMAGE).returncode != 0:
        say("Downloading the simulator (about 2 GB, only the first time) ...")
    # 127.0.0.1: only this computer can reach the simulator. Without it Docker opens the
    # ports to the whole network, and PolyScope's screen has no password.
    ports = [arg for port in PORTS for arg in ("-p", f"127.0.0.1:{port}:{port}")]
    # The image exists for Intel only; on Apple Silicon Docker emulates it (slower, but works)
    result = docker("run", "-d", "--name", CONTAINER, "--platform", "linux/amd64", *ports,
                    IMAGE, f"ROBOT_MODEL={model}", quiet=False)
    if result.returncode != 0:
        fail("the simulator could not be created (details above). "
             "Is another program using one of its ports, e.g. 30004 or 29999?")


def isOpenToNetwork():
    """True for a simulator that other computers can reach (created by an older version)."""
    addresses = docker("inspect", "-f", "{{range .HostConfig.PortBindings}}{{range .}}[{{.HostIp}}]{{end}}{{end}}",
                       CONTAINER).stdout or ""
    return "[]" in addresses or "[0.0.0.0]" in addresses or "[::]" in addresses


def hasBrowserPort():
    return "6080" in (docker("port", CONTAINER).stdout or "")


# --- wait for PolyScope (read only: nothing is sent to the robot but questions) ---------

def robotMode():
    """The robot mode from the dashboard server, or None while it does not answer."""
    try:
        with socket.create_connection(DASHBOARD, timeout=5) as sock:
            reader = sock.makefile("r")
            if "Connected" not in reader.readline():
                return None
            sock.sendall(b"robotmode\n")
            return reader.readline().replace("Robotmode:", "").strip()
    except OSError:
        return None


def waitForPolyScope(timeout=300):
    say("Waiting for PolyScope (the first start can take a few minutes) ...")
    deadline = time.monotonic() + timeout
    # NO_CONTROLLER / BOOTING: PolyScope is still starting
    while (mode := robotMode()) in (None, "", "NO_CONTROLLER", "BOOTING", "DISCONNECTED"):
        if time.monotonic() > deadline:
            fail("the simulator does not answer. Look at its log: docker logs ursim")
        time.sleep(3)
    return mode


# --- main -----------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Start the Universal Robots simulator in Docker")
    parser.add_argument("--recreate", action="store_true",
                        help="delete the simulator container and create it new (programs saved in it are lost)")
    parser.add_argument("--model", default="UR5", help="robot model (default: UR5, a UR5e)")
    parser.add_argument("--nowait", action="store_true", help="leave the simulator running and exit")
    options = parser.parse_args()

    ensureDocker()

    state = containerState()
    if state and options.recreate:
        say("Deleting the old simulator ...")
        docker("rm", "-f", CONTAINER)
        state = None
    if state is None:
        say("Creating the simulator ...")
        createContainer(options.model)
    elif state == "stopped":
        say("Starting the simulator ...")
        if docker("start", CONTAINER).returncode != 0:
            fail("the simulator could not be started. Try: --recreate")
    else:
        say("The simulator is already running.")

    mode = waitForPolyScope()

    say(f"\nSimulator ready: robot IP 127.0.0.1 (robot mode: {mode}).")
    if hasBrowserPort():
        say(f"PolyScope (the robot's screen) opens in the browser: {BROWSER_URL}")
        webbrowser.open(BROWSER_URL)
    else:
        say("PolyScope: use the VNC extension in Docker Desktop (port 5900).")
        say("For PolyScope in the browser, run this once with --recreate.")
    if isOpenToNetwork():
        say("\nWARNING: other computers in your network can reach and operate this simulator.")
        say("To close it, run this once with --recreate (programs saved in the simulator are lost).\n")
    if mode != "RUNNING":
        say("Switch the robot on in PolyScope, as on the real robot: ON, then START.")
    say("Then start robot control with start.command / start.bat (robot_ip in config.json: 127.0.0.1).")

    if options.nowait:
        return
    try:
        input("\nPress Enter to stop the simulator (or close this window to keep it running) ... ")
    except (KeyboardInterrupt, EOFError):
        say()
    say("Stopping the simulator ...")
    docker("stop", CONTAINER)
    say("Stopped.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        say("\nCancelled.")
