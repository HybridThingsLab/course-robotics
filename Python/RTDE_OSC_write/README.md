# Controlling a Universal Robot UR by OSC
:zap: Receives robot poses and joint angles as OSC (Open Sound Control) messages

:car: Drives the robot to the desired pose

:shield: Checks every target first: if it can't be reached or breaks a safety limit, the robot holds where it is and you get a [feedback message](#error-management)

:turtle: Never faster than the [speed limit](#speed-limit) (default 0.5 m/s for the tool, 2 rad/s for the joints), also when the target jumps

:robot: Tested with a UR5e and the simulator (URSim) in Docker

## Prerequisites
:snake: Python 3.12, installed by the first start (see the main README)

:books: Library [ur-rtde](https://sdurobotics.gitlab.io/ur_rtde/index.html) by SDURobotics

:books: Library [python-osc](https://pypi.org/project/python-osc/)

## Start
Start the script in `src`:

| Example | |
| --- | --- |
| `python main.py --driverobot` | the robot chosen in [config.json](../../config.json): the simulator (it has to be running) or the real robot |
| `python main.py --driverobot --ip 192.168.0.10` | this robot instead (its IP: burger menu > About on the teach pendant) |
| `python main.py --help` | all options |

Stop the script with **Ctrl+C**: the robot is stopped and disconnected.

### Dry run (optional)
For safety purposes, the robot does not move until you start the script with the `--driverobot` argument. Without it, the script still connects to the robot (which has to be **up and running**), checks every target and sends feedback, but no motion commands.

### Options
* `--ip` robot IP address (default: the simulator or `robot_ip`, as chosen in config.json)
* `--driverobot` actually move the robot (without it: [dry run](#dry-run-optional))
* `--oschost` address to listen for OSC on. Default `127.0.0.1`: only programs on this computer can control the robot. `0.0.0.0` accepts commands from other computers in the network.
* `--oscport` port for OSC commands (default **10001**)
* `--feedbackhost`, `--feedbackport` where [feedback](#error-management) is sent (default `127.0.0.1`, port **10000**)
* `--frequency` control loop frequency in Hz (default 500). Hint: if the computer can't keep up (check with `--showrate`), try a lower one, e.g. `--frequency 125`
* `--showrate` (or `"show_rate": true` in config.json) shows once per second how often the control loop really runs, e.g. to check if the computer keeps up
* `--locked` ignores all commands until the first `/stop` (used by `start.command` after the connection was lost)
* `--log DEBUG` tells you literally everything (`DEBUG, INFO, WARNING, ERROR, CRITICAL`)

## Speed limit
[config.json](../../config.json) in the project folder sets how fast the robot may move:

```json
"max_tool_speed": 0.5,
"max_joint_speed": 2.0
```

* `"max_tool_speed"`: the tool (TCP) moves at most this fast, in **m/s** (0.5 = 50 cm per second), highest value 1.0
* `"max_joint_speed"`: every joint turns at most this fast, in **rad/s** (2.0 ≈ 115° per second), highest value 3.0
* a higher value stops the script with a hint, so a typo like `20` can't switch the limit off
* the script reads the file when it starts: restart it after a change (Ctrl+C, then start again)

What it does:
* **`/servopose` and `/servojoints`:** the robot moves towards your target, but never faster than the limit. If the target is far away, e.g. because the robot stands somewhere else than your patch expects, it drives there slowly and then follows your patch.
* **`/movejoints`:** a speed above `max_joint_speed` is lowered to it.

:warning: If your patch moves faster than the limit (e.g. a fast LFO or a jumping slider), the robot can't keep up: it lags behind and catches up. Raise the limit in config.json only when you really need it, and **test new values with low speed on the teach pendant**.

The tool speed is calculated for a **UR5e**. For another robot the script shows a warning; the joint speed limit works for every robot.

## OSC messages and modes
The script waits for OSC messages on **port 10001**. Each command switches the script into a mode (state).

| Command | Values | What it does |
| --- | --- | --- |
| `/stop` | – | stops the robot |
| `/servopose` | 6 (+ rotation mode) | follows a tool pose, sent continuously |
| `/servojoints` | 6 | follows joint angles, sent continuously |
| `/movejoints` | 8 | one large move to joint angles |
| `/teachmode` | – | the arm can be moved by hand |

### stop and switching modes
Stop the robot by sending:

`/stop`

When started, the script is in *stop mode*. This is the basic mode from which you can enter all other modes. As soon as you send another command (e.g. `/servopose`), the stop mode is left and the new mode is entered. From then on, the script only accepts messages of the current mode (in this example: `/servopose`), or `/stop`.

`/stop` stops the robot with a fixed deceleration. After that, you may send another command.

### servopose
Expects values very often (e.g. every frame) and drives the robot smoothly towards the latest pose. The pose is the position and rotation of the tool:

`/servopose posX posY posZ rotX rotY rotZ rotationMode` or `/servopose posX posY posZ roll pitch yaw rotationMode`

Have a look at the [rotation modes](#rotation-modes) for the difference.

The positions are values in **meters**, seen from the base (0, 0, 0). They can be negative.

The rotations are expected in **radians** and can be negative, too. When you are dealing with values in degrees, you have to convert them to radians first.

#### Example
`/servopose 0 0.5 0.5 0 0 0`

### servojoints
Similar to [servopose](#servopose), but expecting an angle **in radians** for each joint:

`/servojoints j0 j1 j2 j3 j4 j5`

### movejoints
For large, joint based motions, use the `/movejoints` command. The complete motion path is calculated on the robot itself; you only provide the desired joint angles in **radians**, the speed in **radians per second** and the acceleration in **radians per second²**:

`/movejoints j0 j1 j2 j3 j4 j5 speed acceleration`

#### Example
`/movejoints 0 -1.57 0 -1.57 0 0 0.5 0.5` (slowly to an upright pose)

The underlying command is `moveJ`. New `/movejoints` commands are ignored while a move is running, but `/stop` interrupts it. You get a message when the move starts and when it is finished via the [OSC feedback](#infos).

### teachmode
`/teachmode` switches the robot to freedrive: you can move the arm by hand, like with the freedrive button on the teach pendant. Send `/stop` to end it.

### rotation modes
![diagram rotation](https://upload.wikimedia.org/wikipedia/commons/5/51/Euler_AxisAngle.png)

For `/servopose`, there are two ways to provide the rotation. Add the rotation mode as the 7th value to choose one:

| Rotation mode | Values 4 to 6 | |
| --- | --- | --- |
| `0` or left out | rotX, rotY, rotZ | rotation vector (default) |
| `1` | roll, pitch, yaw | Euler angles |

Any other rotation mode is ignored (with a warning). All angles are in **radians**.

#### 0. Rotation vector (axis-angle)
This is how Universal Robots describes rotations, and what PolyScope shows as RX, RY, RZ. The three values form an arrow: its direction is the axis the tool is rotated around, its length is the angle. This is the blue arrow in the diagram above. It is the common way in robotics, but can be hard to imagine.

#### 1. Roll, pitch, yaw (Euler angles)
A more intuitive way: three rotations one after another, around the X axis (roll), the Y axis (pitch) and the Z axis (yaw), as in aircraft and vehicles. These are the green angles in the diagram above:
![rpy diagram](https://upload.wikimedia.org/wikipedia/commons/thumb/c/c1/Yaw_Axis_Corrected.svg/639px-Yaw_Axis_Corrected.svg.png)

## Error management
### Errors
It is likely that you drive the robot into impossible or forbidden positions at some point. Some reasons why the robot can't reach your desired pose:
* The robot can't find a mathematical solution (inverse kinematics) for the pose, e.g. the pose is too far away for the robot to reach
* The pose is not allowed, e.g. due to safety limits
* The joint angles the robot needs for the pose are not allowed, e.g. due to safety limits

The script checks every target before the robot moves. If it can't be reached, the robot **holds where it is** and the script keeps running, until you send a target that works. You get one of these messages on the OSC feedback channel, **port 10000** (at most once per second each):
* `/iknosolution`
* `/posesafetyviolation`
* `/jointsafetyviolation`

If you receive such a message, there is something wrong with the target you send. Either send another one, or move to a predefined start position with `/movejoints`.

### Infos
During a [movejoints](#movejoints) command, you get these two messages:
* `/movejointsstart` → the move started, further commands are ignored
* `/movejointsfinished` → the move is finished, commands are accepted again

After a `/stop` command, you get this message as soon as the robot is steady, and then every 10 seconds:
* `/stopped`

### Robot not ready
Sometimes the robot can't be controlled, e.g. after a **protective stop** (the arm hit something), an emergency stop, or when it is powered off. The script then keeps running and waits:
* `/robotnotready reason` → once per second while it waits, e.g. `/robotnotready "protective stop"`
* `/robotready` → the robot can be controlled again
* `/robotlocked` → once per second while the robot is ready, but waits for your `/stop`

To continue:
1. Fix the cause on the teach pendant: check the robot and its surroundings, then clear the stop, or power on and release the brakes. The script never clears a stop by itself.
2. Step away from the robot and send **`/stop`** (the stop button in your patch). Until then the robot is **locked** and ignores all commands, so a patch that keeps sending can't move it while somebody still stands next to it. A `/stop` sent before the robot was ready doesn't count.
3. The robot follows the next command, within the speed limit.

If the **network connection** to the robot is lost, robot control ends; `start.command` starts it again as soon as the robot answers, also locked until you send `/stop`. Started on its own, start it again yourself.

## Overview
There are two ways of addressing the robot: **poses** (position and rotation of the tool) and **joints** (an angle for each joint). And two ways of moving: **servo** (follow values sent continuously) and **move** (one planned motion to a target).

|   | **move** | **servo** |
| --- | --- | --- |
| **pose** |  | servopose |
| **joints** | movejoints | servojoints |

:warning: All OSC commands are lowercase.
