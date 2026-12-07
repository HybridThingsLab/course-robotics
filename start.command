#!/bin/bash
# Starts everything on macOS: the simulator (if "simulation" is "yes" in config.json),
# robot control (RTDE_OSC_write) and robot data (RTDE_OSC_read). To start,
# double-click this file in Finder (or run `bash start.command`). Stop with Ctrl+C.
# The settings are in config.json. The first start also installs what is needed.

cd "$(dirname "$0")" || exit 1

# The first time, or if the setup didn't finish: install what is needed
if ! .venv/bin/python -c "import rtde_control, rtde_receive, pythonosc" 2>/dev/null; then
    bash Python/setup.command || exit 1
fi

.venv/bin/python Python/robot.py --driverobot "$@"
