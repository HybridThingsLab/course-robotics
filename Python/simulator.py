"""Starts the Universal Robots simulator (URSim) in Docker. Used by robot.py when
"simulation" is "yes" in config.json.

Starts Docker Desktop if needed, creates the container "ursim" the first time (downloads
about 2 GB) or starts it, opens PolyScope in the browser and waits until the robot is
switched on. It does NOT switch it on: do that in PolyScope, as on the real robot.
The simulator keeps running when robot control ends; stop it in Docker Desktop.
"""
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
MODEL = "UR5"  # a UR5e
RECREATE = "start.bat --recreate" if os.name == "nt" else "bash start.command --recreate"


def say(text):
    print(f"[simulator] {text}", flush=True)


def fail(text):
    say(f"Stopped: {text}")
    sys.exit(1)


def docker(*args, quiet=True):
    return subprocess.run(["docker", *args], capture_output=quiet, text=True)


# --- Docker ---------------------------------------------------------------------------

def ensureDocker():
    if not shutil.which("docker"):
        fail("Docker is not installed. Install Docker Desktop: https://docs.docker.com/desktop/\n"
             '[simulator] Or set "simulation" to "no" in config.json to use the real robot.')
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


def createContainer():
    if docker("image", "inspect", IMAGE).returncode != 0:
        say("Downloading the simulator (about 2 GB, only the first time) ...")
    # 127.0.0.1: only this computer can reach the simulator. Without it Docker opens the
    # ports to the whole network, and PolyScope's screen has no password.
    ports = [arg for port in PORTS for arg in ("-p", f"127.0.0.1:{port}:{port}")]
    # The image exists for Intel only; on Apple Silicon Docker emulates it (slower, but works)
    result = docker("run", "-d", "--name", CONTAINER, "--platform", "linux/amd64", *ports,
                    IMAGE, f"ROBOT_MODEL={MODEL}", quiet=False)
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


# --- used by robot.py -------------------------------------------------------------------

def start(recreate=False):
    """Returns when the simulated robot is switched on and can be controlled."""
    ensureDocker()

    state = containerState()
    if state and recreate:
        say("Deleting the old simulator ...")
        docker("rm", "-f", CONTAINER)
        state = None
    if state is None:
        say("Creating the simulator ...")
        createContainer()
    elif state == "stopped":
        say("Starting the simulator ...")
        if docker("start", CONTAINER).returncode != 0:
            fail(f"the simulator could not be started. Try: {RECREATE}")
    else:
        say("The simulator is already running.")

    mode = waitForPolyScope()
    if isOpenToNetwork():
        say("WARNING: other computers in your network can reach and operate this simulator.")
        say(f"To close it, run this once: {RECREATE} (programs saved in the simulator are lost)")
    if mode == "RUNNING":
        return

    if hasBrowserPort():
        say(f"PolyScope, the robot's screen, opens in the browser: {BROWSER_URL}")
        webbrowser.open(BROWSER_URL)
    else:
        say("PolyScope, the robot's screen: use the VNC extension in Docker Desktop (port 5900).")
    say("Switch the robot on in PolyScope, as on the real robot:")
    say("  1. Confirm Safety Configuration (if it asks)   2. ON   3. START")
    say("Waiting for the robot ... (robot control starts by itself, Ctrl+C to quit)")
    while robotMode() != "RUNNING":
        if containerState() != "running":
            fail("the simulator was stopped.")
        time.sleep(2)
    say("The robot is on.")
