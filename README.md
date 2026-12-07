# Physical Interfaces / Human–robot interaction
winter term 2025/2026

Technical University of Applied Sciences Augsburg, Prof. Andreas Muxel

Control a UR5e robot arm, or its simulator, with OSC (Open Sound Control) from TouchDesigner, Processing, p5.js or any other program.

:book: **Step-by-step instructions**, also for the robot in the lab and if something does not work: [wiki](https://github.com/HybridThingsLab/protobase/wiki/Robotics)

# Start
1. Choose in [config.json](config.json): `"simulation": "yes"` for the simulator, `"no"` for the real robot.
2. Double-click `start.command` (macOS) or `start.bat` (Windows). The first start also installs what is needed.
3. Wait for **"connected!"**. The robot now moves on OSC commands.
4. **Ctrl+C** stops the robot and disconnects.

**Simulator:** needs [Docker Desktop](https://docs.docker.com/desktop/); the first start downloads about 2 GB. PolyScope, the robot's screen, opens in the browser. Switch the robot on there: **Confirm Safety Configuration** (if it asks), **ON**, **START**. The simulator keeps running after Ctrl+C; stop it in Docker Desktop (container `ursim`).

**Real robot:** set `robot_ip` (burger menu > About on the teach pendant). The robot has to be switched on and in Remote mode.

# Settings: config.json

| Setting | Default | Meaning |
| --- | --- | --- |
| `simulation` | `"yes"` | `"yes"`: the simulator, `"no"`: the real robot at `robot_ip` |
| `robot_ip` | | IP of the real robot, not used for the simulator |
| `max_tool_speed` | `0.5` | speed limit for the tool in m/s, at most 1.0 |
| `max_joint_speed` | `2.0` | speed limit for every joint in rad/s, at most 3.0 (2.0 ≈ 115° per second) |
| `show_rate` | `false` | `true` shows how often the control loop runs per second (should be close to 500) |
| `data_rate` | `60` | how often robot data is sent per second, at most 500 |
| `data` | `["actualQ", "actualTCPPose"]` | which [robot data](#robot-data-port-10002) is sent, or `"all"` |

Start again after a change. A wrong value stops the program with a hint. You can write comments with `//`.

<details>
<summary>Complete example, if your file is broken</summary>

```json
{
    "simulation": "yes",
    "robot_ip": "192.168.188.120",

    "max_tool_speed": 0.5, // speed limit for the tool in m/s, at most 1.0
    "max_joint_speed": 2.0, // speed limit for the joints in rad/s, at most 3.0
    "show_rate": false,

    "data_rate": 60,
    "data": ["actualQ", "actualTCPPose"]
}
```

</details>

**Speed limit:** the robot never moves faster than this, also when your target jumps. If your patch is faster, the robot lags behind and catches up. Raise the limit only when you really need it, and **test new values with low speed on the teach pendant**. The tool speed is calculated for a UR5e.

# OSC overview

| Port | Direction | What |
| --- | --- | --- |
| **10001** | you → robot | [commands](#commands-port-10001) |
| **10000** | robot → you | [feedback](#feedback-port-10000) |
| **10002** | robot → you | [robot data](#robot-data-port-10002) |

# Commands (port 10001)

| Command | Values | What it does |
| --- | --- | --- |
| `/stop` | – | stops the robot; after a problem it also [unlocks](#robot-not-ready) it |
| `/servopose` | `x y z rx ry rz mode` | follows a position and rotation of the tool |
| `/servojoints` | `j0 j1 j2 j3 j4 j5` | follows an angle for each joint |
| `/movejoints` | `j0 j1 j2 j3 j4 j5 speed acceleration` | one planned move to joint angles |
| `/teachmode` | – | the arm can be moved by hand, until you send `/stop` |

* **Units:** positions in **meters**, seen from the base of the robot; angles in **radians**; speed in rad/s, acceleration in rad/s².
* **Send `/stop` before you switch** to another command. Until then, other commands are ignored.
* **servo** commands are for values you send continuously, e.g. every frame. **move** is for one large motion: send it once. While it runs, new `/movejoints` are ignored, but `/stop` interrupts it.

Examples:
* `/servopose 0 0.5 0.5 0 0 0 0`
* `/movejoints 0 -1.57 0 -1.57 0 0 0.5 0.5` (slowly to an upright pose)

**Rotation mode**, the last value of `/servopose`: `1` = roll, pitch, yaw (easier to imagine), `0` or left out = rotation vector (as in PolyScope).

<details>
<summary>Rotation modes explained</summary>

**`0` Rotation vector (axis-angle):** this is how Universal Robots describes rotations, and what PolyScope shows as RX, RY, RZ. The three values form an arrow: its direction is the axis the tool is rotated around (the green arrow ê), its length is the angle (θ). It is the common way in robotics, but can be hard to imagine.

<img src="https://upload.wikimedia.org/wikipedia/commons/5/51/Euler_AxisAngle.png" alt="rotation vector: an axis and an angle around it" width="349">

**`1` Roll, pitch, yaw (Euler angles):** three rotations one after another, around the X axis (roll), the Y axis (pitch) and the Z axis (yaw), as in aircraft and vehicles.

![roll, pitch and yaw of an aircraft](https://upload.wikimedia.org/wikipedia/commons/thumb/c/c1/Yaw_Axis_Corrected.svg/500px-Yaw_Axis_Corrected.svg.png)

</details>

# Feedback (port 10000)

| Message | Meaning |
| --- | --- |
| `/stopped` | the robot stands still in stop mode (then every 10 seconds) |
| `/movejointsstart`, `/movejointsfinished` | a `/movejoints` move started / is finished |
| `/iknosolution` | the robot can't reach the target, e.g. it is too far away |
| `/posesafetyviolation`, `/jointsafetyviolation` | the target, or the joint angles for it, break a safety limit |
| `/robotnotready reason` | the robot can't be controlled, e.g. `"protective stop"` |
| `/robotready` | the robot can be controlled again |
| `/robotlocked` | the robot is ready, but waits for your `/stop` |

**Target can't be reached:** every target is checked first. If it doesn't work, the robot holds where it is until you send one that does. If you are stuck, send `/stop` and move to a start position with `/movejoints`.

## Robot not ready
After a **protective stop** (the arm hit something), an emergency stop, power off or a lost connection, the robot is **locked** and ignores all commands. So a patch that keeps sending can't move it while somebody still stands next to it. To continue:

1. Check the robot and its surroundings.
2. Clear the stop on the teach pendant, or switch the robot on again.
3. Step away from the robot.
4. Send **`/stop`** (the stop button in your patch). A `/stop` sent before the robot was ready doesn't count.

The robot then follows the next command.

# Robot data (port 10002)

| Address | Value |
| --- | --- |
| `/ur5e/actualQ/0` … `/5` | joint angles j0 … j5, in radians |
| `/ur5e/actualTCPPose/0` … `/2` | position x, y, z of the tool, in meters, seen from the base |
| `/ur5e/actualTCPPose/3` … `/5` | rotation rx, ry, rz of the tool (rotation vector), in radians |

Choose other data with `data` in [config.json](config.json), e.g. `["actualQ", "actualQd", "robotMode"]`. Only send what you need: `"all"` is 141 values, and each becomes a channel in TouchDesigner.

<details>
<summary>All data</summary>

The address is `/ur5e/<name>` for one value, and `/ur5e/<name>/0`, `/1`, ... for several values. Every update is one OSC bundle.

| Name | Values | Meaning |
| --- | --- | --- |
| `actualQ`, `targetQ` | 6 | joint positions, rad (actual / target) |
| `actualQd`, `targetQd` | 6 | joint speeds, rad/s |
| `targetQdd` | 6 | joint accelerations, rad/s² |
| `actualCurrent`, `targetCurrent` | 6 | joint currents, A |
| `targetMoment` | 6 | joint torques, Nm |
| `actualJointVoltage` | 6 | joint voltages, V |
| `jointTemperatures` | 6 | joint temperatures, °C |
| `jointMode` | 6 | joint modes (number per joint) |
| `jointControlOutput` | 6 | joint control currents, A |
| `actualTCPPose`, `targetTCPPose` | 6 | tool position X, Y, Z (m) and rotation rX, rY, rZ (rad) |
| `actualTCPSpeed`, `targetTCPSpeed` | 6 | tool speed, m/s and rad/s |
| `actualTCPForce` | 6 | force and torque on the tool, N and Nm (estimated) |
| `ftRawWrench` | 6 | raw force/torque sensor values in the tool flange, N and Nm |
| `actualToolAccelerometer` | 3 | tool accelerometer X, Y, Z, m/s² |
| `actualMomentum` | 1 | robot momentum |
| `actualMainVoltage`, `actualRobotVoltage` | 1 | voltages, V |
| `actualRobotCurrent` | 1 | robot current, A |
| `actualExecutionTime` | 1 | controller cycle time, ms |
| `robotMode` | 1 | e.g. 3 = power off, 5 = idle, 7 = running |
| `robotStatus` | 1 | status bits: power on, program running, ... |
| `safetyMode` | 1 | e.g. 1 = normal, 3 = protective stop, 7 = emergency stop |
| `safetyStatusBits` | 1 | safety status bits |
| `runtimeState` | 1 | program: 1 = stopped, 2 = playing, 4 = paused |
| `speedScaling`, `speedScalingCombined` | 1 | speed scaling by the controller, 0 … 1 |
| `targetSpeedFraction` | 1 | speed slider on the teach pendant, 0 … 1 |
| `actualDigitalInputBits`, `actualDigitalOutputBits` | 1 | all digital inputs / outputs as bits of one number |
| `standardAnalogInput0`, `standardAnalogInput1` | 1 | analog inputs, V or mA |
| `standardAnalogOutput0`, `standardAnalogOutput1` | 1 | analog outputs, V or mA |
| `payload` | 1 | payload set in PolyScope, kg |
| `payloadCog` | 3 | payload center of gravity, m |
| `payloadInertia` | 6 | payload inertia, kg·m² |
| `timestamp` | 1 | seconds since the controller started |

</details>

# For developers

<details>
<summary>Start in a terminal, options, code structure</summary>

```bash
source .venv/bin/activate                               # Windows: .venv\Scripts\activate.bat
python Python/robot.py --driverobot                     # what start.command does
python Python/robot.py                                  # dry run: everything is checked, but the robot does not move
python Python/robot.py --driverobot --ip 192.168.0.10   # this robot, whatever config.json says
python Python/robot.py --driverobot --recreate          # create the simulator new (anything saved in it is lost)
```

In VS Code, open the project folder and choose the `.venv` interpreter (Python: Select Interpreter).

| In the folder `Python` | |
| --- | --- |
| `robot.py` | starts everything, used by `start.command` / `start.bat` |
| `settings.py` | reads and checks `config.json` |
| `simulator.py` | starts the simulator in Docker |
| `control/` | robot control: receives commands, moves the robot, sends feedback |
| `data/` | robot data: reads values from the robot and sends them |
| `setup.command`, `setup.bat` | installation, runs by itself at the first start: [uv](https://docs.astral.sh/uv/), Python 3.12 and the libraries, in the versions of `uv.lock` |

Control and data are two processes, so that sending data never delays the control loop. Each can be started on its own, e.g. `python Python/data/main.py` to only read data while the robot is controlled from somewhere else. `--help` lists all options, for example:

* `Python/control/main.py --oschost 0.0.0.0` accepts commands from other computers in the network. By default only this computer can control the robot.
* `Python/control/main.py --frequency 125` is a slower control loop, if the computer can't keep up (check with `show_rate`)
* `Python/control/main.py --feedbackhost`, `Python/data/main.py --oschost` send feedback or data to another computer
* `--log DEBUG` tells you literally everything

Libraries: [ur-rtde](https://sdurobotics.gitlab.io/ur_rtde/index.html) by SDU Robotics, [python-osc](https://pypi.org/project/python-osc/)

</details>

What changed compared to 2025: [CHANGES.md](CHANGES.md)
