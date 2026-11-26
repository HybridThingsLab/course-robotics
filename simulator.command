#!/bin/bash
# Starts the robot simulator (URSim in Docker) on macOS: double-click this file in Finder
# (or run `bash simulator.command`). Needs Docker Desktop: https://docs.docker.com/desktop/
# Run setup.command once before.

cd "$(dirname "$0")" || exit 1

if [ ! -x .venv/bin/python ]; then
    echo "The Python environment is missing: run setup.command first."
    exit 1
fi

.venv/bin/python Python/simulator.py "$@"
