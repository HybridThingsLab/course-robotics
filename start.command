#!/bin/bash
# Starts robot control (RTDE_OSC_write) and robot data (RTDE_OSC_read) together on macOS:
# double-click this file in Finder (or run `bash start.command`). Stop with Ctrl+C.
# The robot IP is set in config.json. Run setup.command once before.

cd "$(dirname "$0")" || exit 1

if [ ! -x .venv/bin/python ]; then
    echo "The Python environment is missing: run setup.command first."
    exit 1
fi

.venv/bin/python Python/robot.py --driverobot
