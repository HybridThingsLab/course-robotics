"""Reads config.json in the project folder: the settings for all scripts.

Anything that is missing gets its default. A wrong value stops the script with a hint,
so nobody drives the robot with settings they didn't mean. Comments with // are allowed,
and names that start with "_" are ignored.
"""
import difflib
import json
import re
from pathlib import Path

CONFIG = Path(__file__).resolve().parent.parent / "config.json"

SIMULATOR_IP = "127.0.0.1"  # the simulator in Docker on this computer

DEFAULTS = {
    "simulation": "yes",  # "yes": the simulator, "no": the real robot at robot_ip
    "robot_ip": "",
    "max_tool_speed": 0.5,  # m/s
    "max_joint_speed": 2.0,  # rad/s
    "show_rate": False,
    "data_rate": 60,  # per second
    "data": ["actualQ", "actualTCPPose"],
}

# The highest values config.json can set. Fixed here on purpose: a typo like 20 instead of
# 2.0 must not switch the speed limit off. (A UR5e joint turns at most about 3.14 rad/s.)
HIGHEST = {"max_tool_speed": 1.0, "max_joint_speed": 3.0, "data_rate": 500}


def stop(problem):
    raise SystemExit(f"config.json: {problem}")


def removeComments(text):
    """JSON has no comments, so remove // and the rest of the line, but not inside quotes."""
    return re.sub(r'("(?:\\.|[^"\\\n])*")|//[^\n]*', lambda match: match[1] or "", text)


def load():
    """All settings as a dictionary, checked. "simulation" is True or False in it, and
    "robot_ip" is the robot to use: with the simulation always the simulator."""
    settings = dict(DEFAULTS)
    if CONFIG.exists():
        try:
            loaded = json.loads(removeComments(CONFIG.read_text(encoding="utf-8-sig")))
        except ValueError as error:
            stop(f"can't be read ({error}).\nCheck the commas and quotes (\"yes\" and \"no\" need quotes). A complete example is in the README.")
        if not isinstance(loaded, dict):
            stop("has to start with { and end with }")
        for name in loaded:
            if name not in DEFAULTS and not name.startswith("_"):
                close = difflib.get_close_matches(name, DEFAULTS, n=1)
                hint = f'did you mean "{close[0]}"?' if close else "possible: " + ", ".join(DEFAULTS)
                stop(f'unknown setting "{name}" - {hint}')
        settings.update(loaded)

    for name, highest in HIGHEST.items():
        value = settings[name]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 < value <= highest:
            stop(f'"{name}" has to be a number above 0 and at most {highest:g}, not {json.dumps(value)}')
    if not isinstance(settings["show_rate"], bool):
        stop('"show_rate" has to be true or false (without quotes)')

    simulation = {"yes": True, "no": False, "true": True, "false": False}.get(
        str(settings["simulation"]).strip().lower())
    if simulation is None:
        stop('"simulation" has to be "yes" or "no"')
    settings["simulation"] = simulation
    if simulation:
        settings["robot_ip"] = SIMULATOR_IP
    else:
        ip = settings["robot_ip"]
        if not isinstance(ip, str) or not ip.strip():
            stop('"robot_ip" has to be the IP address of the robot when "simulation" is "no", e.g. "192.168.0.10"')
        settings["robot_ip"] = ip.strip()
    return settings
