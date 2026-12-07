# Physical Interfaces / Human–robot interaction
winter term 2025/2026

Technical University of Applied Sciences Augsburg, Prof. Andreas Muxel

Control a UR5e robot arm, or its simulator, with OSC (Open Sound Control) from TouchDesigner, Processing, p5.js or any other program. Step-by-step instructions, also for the robot in the lab: https://github.com/HybridThingsLab/protobase/wiki/Robotics

**Contents:** [Start](#start) · [Settings](#settings-configjson) · [OSC overview](#osc-overview) · [Commands](#commands-port-10001) · [Feedback](#feedback-port-10000) · [Robot data](#robot-data-port-10002) · [For developers](#for-developers)

# Start
1. Choose in [config.json](config.json): `"simulation": "yes"` for the simulator, `"no"` for the real robot.
2. Double-click `start.command` (macOS) or `start.bat` (Windows).

That's all: the first start also installs what is needed, [uv](https://docs.astral.sh/uv/), Python 3.12 and the libraries `ur-rtde` and `python-osc` (in `.venv`, versions from `uv.lock`).

If macOS blocks the file: System Settings → Privacy & Security → **Open Anyway**, or run `bash start.command` in a terminal. On Windows: **More info → Run anyway**.

The robot moves on OSC commands. **Ctrl+C** stops the robot and disconnects.

## Simulator: `"simulation": "yes"`
Needs [Docker Desktop](https://docs.docker.com/desktop/). The first start downloads the simulator (about 2 GB). Every start opens PolyScope, the robot's screen, in the browser if the robot is off. Switch the robot on there, as on the real robot:
1. **Confirm Safety Configuration** (if it asks)
2. **ON**
3. **START**

Then robot control starts by itself. The real robot is not used, whatever `robot_ip` says.

The simulator keeps running after Ctrl+C, so the next start is quick. Stop it in Docker Desktop (container `ursim`). To delete it and create it new: `bash start.command --recreate`, on Windows `start.bat --recreate` in a terminal (anything saved in the simulator is lost).

Only your own computer can reach the simulator. If you created it with an older version or with the `docker run` command from the wiki, other computers in your network can reach it too: create it new once.

## Real robot: `"simulation": "no"`
Set `robot_ip` to the robot's IP (burger menu > About on the teach pendant). The robot has to be switched on and in Remote mode.

# Settings: config.json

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
| `max_tool_speed` | [speed limit](#speed-limit) for the tool in m/s, at most 1.0 |
| `max_joint_speed` | speed limit for every joint in rad/s, at most 3.0 |
| `show_rate` | `true` shows once per second how often the control loop runs, e.g. to check if the computer keeps up (should be close to 500) |
| `data_rate` | how often robot data is sent, per second, at most 500 |
| `data` | [which robot data](#all-data) is sent, or `"all"` |

A wrong value or a misspelled name stops the program with a hint. After a change, start again (Ctrl+C first).

## Speed limit
The robot never moves faster than `max_tool_speed` (0.5 = 50 cm per second) and `max_joint_speed` (2.0 ≈ 115° per second). The highest values, 1.0 and 3.0, are fixed in the code, so a typo like `20` can't switch the limit off.

* **`/servopose` and `/servojoints`:** the robot moves towards your target, but never faster than the limit. If the target is far away, e.g. because the robot stands somewhere else than your patch expects, it drives there slowly and then follows your patch.
* **`/movejoints`:** a speed above `max_joint_speed` is lowered to it.

:warning: If your patch moves faster than the limit (e.g. a fast LFO or a jumping slider), the robot can't keep up: it lags behind and catches up. Raise the limit in config.json only when you really need it, and **test new values with low speed on the teach pendant**.

The tool speed is calculated for a **UR5e**. For another robot you get a warning; the joint speed limit works for every robot.

# OSC overview

| Port | Direction | What |
| --- | --- | --- |
| **10001** | you → robot | [commands](#commands-port-10001), e.g. `/servopose` |
| **10000** | robot → you | [feedback](#feedback-port-10000), e.g. `/stopped` |
| **10002** | robot → you | [robot data](#robot-data-port-10002), e.g. joint angles |

All on your own computer (`127.0.0.1`). All commands are lowercase.

# Commands (port 10001)
Each command switches the robot control into a mode.

| Command | Values | What it does |
| --- | --- | --- |
| `/stop` | – | stops the robot; after a problem it also [unlocks](#robot-not-ready) it |
| `/servopose` | 6 (+ rotation mode) | follows a tool pose, sent continuously |
| `/servojoints` | 6 | follows joint angles, sent continuously |
| `/movejoints` | 8 | one large move to joint angles |
| `/teachmode` | – | the arm can be moved by hand |

There are two ways of addressing the robot: **poses** (position and rotation of the tool) and **joints** (an angle for each joint). And two ways of moving: **servo** (follow values sent continuously) and **move** (one planned motion to a target).

## stop and switching modes
Stop the robot by sending:

`/stop`

When started, the robot control is in *stop mode*. This is the basic mode from which you can enter all other modes. As soon as you send another command (e.g. `/servopose`), the stop mode is left and the new mode is entered. From then on, it only accepts messages of the current mode (in this example: `/servopose`), or `/stop`.

`/stop` stops the robot with a fixed deceleration. After that, you may send another command.

## servopose
Expects values very often (e.g. every frame) and drives the robot smoothly towards the latest pose. The pose is the position and rotation of the tool:

`/servopose posX posY posZ rotX rotY rotZ rotationMode` or `/servopose posX posY posZ roll pitch yaw rotationMode`

Have a look at the [rotation modes](#rotation-modes) for the difference.

The positions are values in **meters**, seen from the base (0, 0, 0). They can be negative.

The rotations are expected in **radians** and can be negative, too. When you are dealing with values in degrees, you have to convert them to radians first.

Example: `/servopose 0 0.5 0.5 0 0 0`

## servojoints
Similar to [servopose](#servopose), but expecting an angle **in radians** for each joint:

`/servojoints j0 j1 j2 j3 j4 j5`

## movejoints
For large, joint based motions, use the `/movejoints` command. The complete motion path is calculated on the robot itself; you only provide the desired joint angles in **radians**, the speed in **radians per second** and the acceleration in **radians per second²**:

`/movejoints j0 j1 j2 j3 j4 j5 speed acceleration`

Example: `/movejoints 0 -1.57 0 -1.57 0 0 0.5 0.5` (slowly to an upright pose)

The underlying command is `moveJ`. New `/movejoints` commands are ignored while a move is running, but `/stop` interrupts it. You get a message when the move starts and when it is finished via the [OSC feedback](#feedback-port-10000).

## teachmode
`/teachmode` switches the robot to freedrive: you can move the arm by hand, like with the freedrive button on the teach pendant. Send `/stop` to end it.

## rotation modes
![diagram rotation](https://upload.wikimedia.org/wikipedia/commons/5/51/Euler_AxisAngle.png)

For `/servopose`, there are two ways to provide the rotation. Add the rotation mode as the 7th value to choose one:

| Rotation mode | Values 4 to 6 | |
| --- | --- | --- |
| `0` or left out | rotX, rotY, rotZ | rotation vector (default) |
| `1` | roll, pitch, yaw | Euler angles |

Any other rotation mode is ignored (with a warning). All angles are in **radians**.

### 0. Rotation vector (axis-angle)
This is how Universal Robots describes rotations, and what PolyScope shows as RX, RY, RZ. The three values form an arrow: its direction is the axis the tool is rotated around, its length is the angle. This is the blue arrow in the diagram above. It is the common way in robotics, but can be hard to imagine.

### 1. Roll, pitch, yaw (Euler angles)
A more intuitive way: three rotations one after another, around the X axis (roll), the Y axis (pitch) and the Z axis (yaw), as in aircraft and vehicles. These are the green angles in the diagram above:
![rpy diagram](https://upload.wikimedia.org/wikipedia/commons/thumb/c/c1/Yaw_Axis_Corrected.svg/639px-Yaw_Axis_Corrected.svg.png)

# Feedback (port 10000)

| Message | Meaning |
| --- | --- |
| `/iknosolution`, `/posesafetyviolation`, `/jointsafetyviolation` | the target [can't be reached](#target-cant-be-reached) |
| `/movejointsstart`, `/movejointsfinished` | a `/movejoints` move started (further commands are ignored) / is finished |
| `/stopped` | the robot stands still in stop mode: right after stopping, then every 10 seconds |
| `/robotnotready reason`, `/robotready`, `/robotlocked` | the [robot is not ready](#robot-not-ready), e.g. after a protective stop |

## Target can't be reached
It is likely that you drive the robot into impossible or forbidden positions at some point. Some reasons why the robot can't reach your desired pose:
* The robot can't find a mathematical solution (inverse kinematics) for the pose, e.g. the pose is too far away for the robot to reach
* The pose is not allowed, e.g. due to safety limits
* The joint angles the robot needs for the pose are not allowed, e.g. due to safety limits

Every target is checked before the robot moves. If it can't be reached, the robot **holds where it is** until you send a target that works. You get one of these messages (at most once per second each):
* `/iknosolution`
* `/posesafetyviolation`
* `/jointsafetyviolation`

If you receive such a message, there is something wrong with the target you send. Either send another one, or move to a predefined start position with `/movejoints`.

## Robot not ready
Sometimes the robot can't be controlled, e.g. after a **protective stop** (the arm hit something), an emergency stop, or when it is powered off. The robot control then waits:
* `/robotnotready reason` → once per second while it waits, e.g. `/robotnotready "protective stop"`
* `/robotready` → the robot can be controlled again
* `/robotlocked` → once per second while the robot is ready, but waits for your `/stop`

To continue:
1. Fix the cause on the teach pendant: check the robot and its surroundings, then clear the stop, or power on and release the brakes. The program never clears a stop by itself.
2. Step away from the robot and send **`/stop`** (the stop button in your patch). Until then the robot is **locked** and ignores all commands, so a patch that keeps sending can't move it while somebody still stands next to it. A `/stop` sent before the robot was ready doesn't count.
3. The robot follows the next command, within the speed limit.

If the **network connection** to the robot is lost, robot control starts again by itself as soon as the robot answers, also locked until you send `/stop`.

# Robot data (port 10002)
By default you get the joint positions and the tool pose, for example to visualize or record the robot's movement. `data` and `data_rate` in [config.json](config.json) set what is sent and how often, e.g. `"data": ["actualQ", "actualQd", "robotMode"]`, or `"all"`. Only send what you need: `"all"` is 141 values per update, and each becomes a channel in TouchDesigner.

Every update is one OSC bundle with one message per value. The address is `/ur5e/<name>` for one value, and `/ur5e/<name>/0`, `/1`, ... for several values. The default data:

| Address | Value |
| --- | --- |
| `/ur5e/actualQ/0` … `/ur5e/actualQ/5` | actual joint positions j0 … j5, in radians |
| `/ur5e/actualTCPPose/0` … `/ur5e/actualTCPPose/2` | tool center point position X, Y, Z, in meters, seen from the base |
| `/ur5e/actualTCPPose/3` … `/ur5e/actualTCPPose/5` | tool center point rotation rX, rY, rZ (rotation vector), in radians |

## All data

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

# For developers

```bash
source .venv/bin/activate                               # Windows: .venv\Scripts\activate.bat
python Python/robot.py --driverobot                     # what start.command does
python Python/robot.py                                  # dry run: everything is checked, but the robot does not move
python Python/robot.py --driverobot --ip 192.168.0.10   # this robot, whatever config.json says
```

In VS Code, open the project folder and choose the `.venv` interpreter (Python: Select Interpreter).

| In the folder `Python` | |
| --- | --- |
| `robot.py` | starts everything, used by `start.command` / `start.bat` |
| `settings.py` | reads and checks `config.json` |
| `simulator.py` | starts the simulator in Docker |
| `control/` | robot control: receives commands, moves the robot, sends feedback |
| `data/` | robot data: reads values from the robot and sends them |
| `setup.command`, `setup.bat` | installation, runs by itself at the first start |

Control and data are two processes, so that sending data never delays the control loop (500 times per second). Each can be started on its own, e.g. `python Python/data/main.py` to only read data while the robot is controlled from somewhere else. `--help` lists the options.

Useful options of `Python/control/main.py`:
* `--oschost 0.0.0.0` accepts commands from other computers in the network. Default `127.0.0.1`: only this computer can control the robot.
* `--oscport`, `--feedbackhost`, `--feedbackport` other ports or another computer for the feedback
* `--frequency 125` a slower control loop, if the computer can't keep up (check with `"show_rate": true`)
* `--log DEBUG` tells you literally everything

Useful options of `Python/data/main.py`: `--oschost`, `--oscport` where the data is sent, `--rate` how often.

Libraries: [ur-rtde](https://sdurobotics.gitlab.io/ur_rtde/index.html) by SDU Robotics, [python-osc](https://pypi.org/project/python-osc/). What changed compared to 2025: [CHANGES.md](CHANGES.md)
