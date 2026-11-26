#!/bin/bash
# Starts robot control (RTDE_OSC_write) and robot data (RTDE_OSC_read) together on macOS:
# double-click this file in Finder (or run `bash start.command`). Stop with Ctrl+C.
# Run setup.command once before.

cd "$(dirname "$0")" || exit 1

if [ ! -x .venv/bin/python ]; then
    echo "The Python environment is missing: run setup.command first."
    exit 1
fi

echo "Robot IP address - press Enter for the simulator in Docker (127.0.0.1)."
echo "Real robot: burger menu > About on the teach pendant."
read -r -p "IP: " IP
IP="${IP:-127.0.0.1}"

echo
echo "Starting with robot $IP - the robot WILL move on OSC commands. Stop with Ctrl+C."
echo "OSC: commands to port 10001, feedback on 10000, robot data on 10002."
echo
.venv/bin/python Python/robot.py --driverobot --ip "$IP"
