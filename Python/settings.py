"""Reads config.json in the project folder: the settings for all scripts.

Anything that is missing gets its default. A wrong value stops the script with a hint,
so nobody drives the robot with settings they didn't mean. Names that start with "_" are
ignored, e.g. "_robot_ip" to note down a second address.
"""
import difflib
import json
from pathlib import Path

CONFIG = Path(__file__).resolve().parent.parent / "config.json"

DEFAULTS = {
    "robot_ip": "127.0.0.1",  # the simulator in Docker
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


def load():
    """All settings as a dictionary, checked."""
    settings = dict(DEFAULTS)
    if CONFIG.exists():
        try:
            loaded = json.loads(CONFIG.read_text(encoding="utf-8-sig"))
        except ValueError as error:
            stop(f"can't be read ({error}).\nCheck the commas and quotes. A complete example is in the README.")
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

    ip = settings["robot_ip"]
    if not isinstance(ip, str) or not ip.strip():
        stop('"robot_ip" has to be text, e.g. "192.168.0.10"')
    # "localhost" can also mean the IPv6 address ::1, where the simulator doesn't answer
    settings["robot_ip"] = "127.0.0.1" if ip.strip().lower() == "localhost" else ip.strip()
    return settings
