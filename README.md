# Physical Interfaces / Human–robot interaction
winter term 2025/2026

Technical University of Applied Sciences Augsburg, Prof. Andreas Muxel

# Start
1. Choose in [config.json](config.json): `"simulation": "yes"` for the simulator, `"no"` for the real robot.
2. Double-click `start.command` (macOS) or `start.bat` (Windows).

That's all: the first start also installs what is needed, [uv](https://docs.astral.sh/uv/), Python 3.12 and the libraries `ur-rtde` and `python-osc` (in `.venv`, versions from `uv.lock`).

If macOS blocks the file: System Settings → Privacy & Security → **Open Anyway**, or run `bash start.command` in a terminal. On Windows: **More info → Run anyway**.

It starts two scripts in one window:
* [RTDE_OSC_write](Python/RTDE_OSC_write): controls the robot, OSC commands to port **10001**, feedback on port **10000**
* [RTDE_OSC_read](Python/RTDE_OSC_read): sends joint positions and tool pose to port **10002**

The robot moves on OSC commands. **Ctrl+C** stops both scripts, stops the robot and disconnects.

## Simulator: `"simulation": "yes"`
Needs [Docker Desktop](https://docs.docker.com/desktop/). The first start downloads the simulator (about 2 GB). Every start opens PolyScope, the robot's screen, in the browser if the robot is off. Switch the robot on there, as on the real robot:
1. **Confirm Safety Configuration** (if it asks)
2. **ON**
3. **START**

Then the scripts start by themselves. The real robot is not used, whatever `robot_ip` says.

The simulator keeps running after Ctrl+C, so the next start is quick. Stop it in Docker Desktop (container `ursim`). To delete it and create it new: `bash start.command --recreate`, on Windows `start.bat --recreate` in a terminal (anything saved in the simulator is lost).

Only your own computer can reach the simulator. If you created it with an older version or with the `docker run` command from the wiki, other computers in your network can reach it too: create it new once.

## Real robot: `"simulation": "no"`
Set `robot_ip` to the robot's IP (burger menu > About on the teach pendant). The robot has to be switched on and in Remote mode.

## All settings: config.json

```json
{
    "simulation": "yes",
    "robot_ip": "192.168.188.120",

    "max_tool_speed": 0.5,
    "max_joint_speed": 2.0,
    "show_rate": false,

    "data_rate": 60,
    "data": ["actualQ", "actualTCPPose"]
}
```

| Setting | Meaning |
| --- | --- |
| `simulation` | `"yes"`: the simulator, `"no"`: the real robot |
| `robot_ip` | IP of the real robot, only used with `"simulation": "no"` |
| `max_tool_speed` | [speed limit](Python/RTDE_OSC_write#speed-limit) for the tool in m/s, at most 1.0 |
| `max_joint_speed` | speed limit for every joint in rad/s, at most 3.0 |
| `show_rate` | `true` shows once per second how often the control loop runs, e.g. to check if the computer keeps up (should be close to 500) |
| `data_rate` | how often robot data is sent, per second, at most 500 |
| `data` | [which robot data](Python/RTDE_OSC_read#choose-the-data) is sent, or `"all"` |

A wrong value stops the script with a hint. After a change, start again.

## In a terminal

```bash
source .venv/bin/activate
python Python/robot.py --driverobot                     # what start.command does
python Python/robot.py --driverobot --ip 192.168.0.10   # this robot, whatever config.json says
```

Without `--driverobot` it is a dry run: everything is checked, but the robot does not move. On Windows activate with `.venv\Scripts\activate.bat` and use `\` in paths.

Each script can also be started on its own, see its README. In VS Code, open the project folder and choose the `.venv` interpreter (Python: Select Interpreter).

# How to use robot (UR5e)
visit https://github.com/HybridThingsLab/protobase/wiki/Robotics
