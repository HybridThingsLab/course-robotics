#!/bin/bash
# Starts the robot simulator (URSim in Docker) on macOS: double-click this file in Finder
# (or run `bash simulator.command`). Needs Docker Desktop: https://docs.docker.com/desktop/
# The first start also installs what is needed.

cd "$(dirname "$0")" || exit 1

# The first time, or if the setup didn't finish: install what is needed
if ! .venv/bin/python -c "import rtde_control, rtde_receive, pythonosc" 2>/dev/null; then
    bash setup.command || exit 1
fi

.venv/bin/python Python/simulator.py "$@"
