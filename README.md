# Physical Interfaces / Human–robot interaction
winter term 2025/2026

Technical University of Applied Sciences Augsburg, Prof. Andreas Muxel

# Python setup (uv)
In the project folder, double-click `setup.command` (macOS) or `setup.bat` (Windows). It installs [uv](https://docs.astral.sh/uv/) if needed, creates a Python 3.12 environment in `.venv` and installs `ur-rtde` and `python-osc`. Running it again is safe.

If macOS blocks the file: System Settings → Privacy & Security → **Open Anyway**, or run `bash setup.command` in a terminal. On Windows: **More info → Run anyway**.

# Start robot control and robot data
Double-click `start.command` (macOS) or `start.bat` (Windows). It asks for the robot IP (press Enter for the simulator in Docker) and starts both scripts in one window:

* [RTDE_OSC_write](Python/RTDE_OSC_write): controls the robot, OSC commands to port **10001**, feedback on port **10000**
* [RTDE_OSC_read](Python/RTDE_OSC_read): sends joint positions and tool pose to port **10002**

The robot moves on OSC commands. **Ctrl+C** stops both scripts, stops the robot and disconnects.

Or in a terminal in the project folder:

```bash
source .venv/bin/activate
python Python/robot.py --driverobot                     # simulator in Docker
python Python/robot.py --driverobot --ip 192.168.0.10   # real robot (IP: burger menu > About on the teach pendant)
```

Without `--driverobot` it is a dry run: everything is checked, but the robot does not move. On Windows activate with `.venv\Scripts\activate.bat` and use `\` in paths.

Each script can also be started on its own, see its README. In VS Code, open the project folder and choose the `.venv` interpreter (Python: Select Interpreter).

# How to use robot (UR5e)
visit https://github.com/HybridThingsLab/protobase/wiki/Robotics
