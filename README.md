# Physical Interfaces / Human–robot interaction
winter term 2025/2026

Technical University of Applied Sciences Augsburg, Prof. Andreas Muxel

# Installation
There is nothing to install by hand: the first time you double-click one of the files below, it installs [uv](https://docs.astral.sh/uv/) if needed, a Python 3.12 environment in `.venv`, and `ur-rtde` and `python-osc` in the versions listed in `uv.lock`. You can also run only this step with `setup.command` (macOS) or `setup.bat` (Windows).

If macOS blocks a file: System Settings → Privacy & Security → **Open Anyway**, or run it in a terminal, e.g. `bash start.command`. On Windows: **More info → Run anyway**.

# Start the simulator (optional)
Needs [Docker Desktop](https://docs.docker.com/desktop/). Double-click `simulator.command` (macOS) or `simulator.bat` (Windows). It starts Docker Desktop if needed, creates the simulator the first time (about 2 GB download) or starts it, and opens PolyScope, the robot's screen, in the browser.

Switch the robot on in PolyScope, as on the real robot: **ON**, then **START**. Press Enter in the simulator window to stop it, or close the window to keep it running.

Only your own computer can reach the simulator. If you created it earlier, with an older version or with the `docker run` command from the wiki, other computers in your network can reach and operate it too. Create it new once to close it: `bash simulator.command --recreate` (anything saved in the simulator is lost).

# Start robot control and robot data
First set the robot IP in [config.json](config.json). This file has the settings for all scripts:

```json
{
    "robot_ip": "127.0.0.1",

    "max_tool_speed": 0.5,
    "max_joint_speed": 2.0,
    "show_rate": false,

    "data_rate": 60,
    "data": ["actualQ", "actualTCPPose"]
}
```

| Setting | Meaning |
| --- | --- |
| `robot_ip` | `127.0.0.1` or `localhost` is the simulator in Docker. For the real robot use its IP (burger menu > About on the teach pendant), e.g. `"192.168.0.10"` |
| `max_tool_speed` | [speed limit](Python/RTDE_OSC_write#speed-limit) for the tool in m/s, at most 1.0 |
| `max_joint_speed` | speed limit for every joint in rad/s, at most 3.0 |
| `show_rate` | `true` shows once per second how often the control loop runs, e.g. to check if the computer keeps up (should be close to 500) |
| `data_rate` | how often robot data is sent, per second, at most 500 |
| `data` | [which robot data](Python/RTDE_OSC_read#choose-the-data) is sent, or `"all"` |

A setting you leave out gets the value shown above. A wrong value stops the script with a hint. Names that start with `_` are ignored, so you can note down a second IP as `"_robot_ip"`. After a change, start the scripts again.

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
