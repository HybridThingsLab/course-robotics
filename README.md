# Physical Interfaces / Human–robot interaction
winter term 2025/2026

Technical University of Applied Sciences Augsburg, Prof. Andreas Muxel

# Python setup (uv)
In the project folder, double-click `setup.command` (macOS) or `setup.bat` (Windows). It installs [uv](https://docs.astral.sh/uv/) if needed, creates a Python 3.12 environment in `.venv` and installs `ur-rtde` and `python-osc`. Running it again is safe.

If macOS blocks the file: System Settings → Privacy & Security → **Open Anyway**, or run `bash setup.command` in a terminal. On Windows: **More info → Run anyway**.

# Start the simulator (optional)
Needs [Docker Desktop](https://docs.docker.com/desktop/). Double-click `simulator.command` (macOS) or `simulator.bat` (Windows). It starts Docker Desktop if needed, creates the simulator the first time (about 2 GB download) or starts it, and opens PolyScope, the robot's screen, in the browser.

Switch the robot on in PolyScope, as on the real robot: **ON**, then **START**. Press Enter in the simulator window to stop it, or close the window to keep it running.

If the simulator was created earlier with the `docker run` command from the wiki, PolyScope only opens via the VNC extension in Docker Desktop. For the browser, create it new once: `bash simulator.command --recreate` (anything saved in the simulator is lost).

# Start robot control and robot data
First set the robot IP in [config.json](config.json):

```json
{
    "robot_ip": "127.0.0.1",
    "show_rate": false
}
```

* `"robot_ip"`: `127.0.0.1` is the simulator in Docker. For the real robot use its IP (burger menu > About on the teach pendant), e.g. `"192.168.0.10"`.
* `"show_rate"`: `true` shows once per second how often the control loop runs, e.g. to check if the computer keeps up (should be close to 500). Optional, `false` if left out.

Then double-click `start.command` (macOS) or `start.bat` (Windows). It starts both scripts in one window:

* [RTDE_OSC_write](Python/RTDE_OSC_write): controls the robot, OSC commands to port **10001**, feedback on port **10000**
* [RTDE_OSC_read](Python/RTDE_OSC_read): sends joint positions and tool pose to port **10002**

The robot moves on OSC commands. **Ctrl+C** stops both scripts, stops the robot and disconnects.

Or in a terminal in the project folder:

```bash
source .venv/bin/activate
python Python/robot.py --driverobot                     # robot IP from config.json
python Python/robot.py --driverobot --ip 192.168.0.10   # this IP instead of config.json
```

Without `--driverobot` it is a dry run: everything is checked, but the robot does not move. On Windows activate with `.venv\Scripts\activate.bat` and use `\` in paths.

Each script can also be started on its own, see its README. In VS Code, open the project folder and choose the `.venv` interpreter (Python: Select Interpreter).

# How to use robot (UR5e)
visit https://github.com/HybridThingsLab/protobase/wiki/Robotics
