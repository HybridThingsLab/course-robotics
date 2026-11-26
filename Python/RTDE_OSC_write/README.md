# Controlling a Universal Robot UR by OSC
:zap: Receives robot poses as OSC (Open Sound Control) messages

:car: Drives the robot to the desired pose

:x: Script stops when joints are in singularities, IK can't be reached, or security violation 

:robot: Tested with a UR5e

## Prerequisites
:snake: Python 3.12, set up with `setup.command` / `setup.bat` in the project folder (see the main README)

:books: Library [ur-rtde](https://sdurobotics.gitlab.io/ur_rtde/index.html) by SDURobotics

:books: Library [python-osc](https://pypi.org/project/python-osc/)

## Script control
Start the script in `src`:

| Example | |
| --- | --- |
| `python main.py --driverobot` | simulator in Docker on this computer (IP 127.0.0.1) |
| `python main.py --driverobot --ip 192.168.0.10` | real robot (its IP: burger menu > About on the teach pendant) |
| `python main.py --help` | all options |

### Dry run (optional)
For safety purposes, the robot does not move until you start the script with the `--driverobot` argument. Without it, the script still connects to the robot (which has to be **up and running**), checks every target and sends feedback, but no motion commands.

### Options
* `--ip` robot IP address (default `127.0.0.1`, the simulator in Docker)
* `--oschost` address to listen for OSC on. Default `127.0.0.1`: only programs on this computer can control the robot. `0.0.0.0` accepts commands from other computers in the network.
* `--oscport` port for OSC commands (default **10001**)
* `--feedbackhost`, `--feedbackport` where [feedback](#error-management) is sent (default `127.0.0.1`, port **10000**).
* `--frequency` control loop frequency in Hz (default 500)
* `--docker` runs the control loop at 125 Hz. Not needed any more, the simulator in Docker also works at 500 Hz.
* `--log DEBUG` tells you literally everything (`DEBUG, INFO, WARNING, ERROR, CRITICAL`)

Stop the script with **Ctrl+C**: the robot is stopped and disconnected.


## OSC messages and modes
The script waits for OSC messages on port 10001. By sending the commands described, you can switch through the states or modes.

### stop and switching states

Stop the robot by sending:

`\stop`

When started, the script will be in *stop-Mode*. This is the basic state from which you can enter all other states. As soon as you send another command (e.g. servoPose), the stop mode will be left, and the new state will be entered. From now on, the script will only accept osc messages, belonging to the current runstate (in our example: servoPose messages), or a stop command.

By sending a *stop* command, the robot will be stopped with a fixed deceleration. After stopping, you may send another command.


### servopose
Expects values very often and tries to drive the robot to the closest point by issueing an internal controlloop.
OSC messages have to be formed in an endeffector pose vector6d format like this:

`\servopose posX posY posZ rotX rotY rotZ rotationMode` or `\servopose posX posY posZ roll pitch yaw rotationMode`

Have a look at our [rotation modes](#rotation-modes) for a deeper understanding.

The positions are values given in meters, seen from the base (0, 0, 0). They can be negative.

The rotations are expected to be in **radians** and can be negative, too. When you are dealing with values in degrees, you have to convert them to radians first.

#### Example:
`\servopose 0 0.5 0.5 0 0 0`

### servoJoints
Similar to [servopose](#servopose), but expecting angles **in radians** for each joint.

`\servojoints j0 j1 j2 j3 j4 j5`


### movejoints
For large, joint based motions, you can use the `movejoints` command. The complete motionpath is calculated on the machine itself, you only provide the desired joint angles in **radians**, speed in **radians per second** and acceleration in **radians per second^2**. 

`\movejoints j0 j1 j2 j3 j4 j5 speed acceleration`

The underlying command is the `moveJ` command. New `movejoints` commands are ignored while a move is running, but a `stop` command interrupts it. You get corresponding information (move started & finished) via the [OSC return channel](#infos).

### rotation modes
![diagram rotation](https://upload.wikimedia.org/wikipedia/commons/5/51/Euler_AxisAngle.png)

When stated in this doc, you have to ways to provide the rotational information for your osc command:
#### 1. Euclidian rotation
This is the common way to describe rotations in robotics. You provide the rotational parts in 3 axis (X, Y, Z). These would be the blue axis in the diagram above. While this is the common way to deal with rotations robotics, it can be a little bit hard to understand.

#### 2. Euler rotation
This requires additional math, but gives you a more intuitive way to deal with rotations. These are used for example in aerospace and vehicle dynamics and describe the rotation in three angles: Roll, Pitch and Yaw. This is the green arrow in the diagram above. Within this arrow the rotations are described like here:
![rpy diagram](https://upload.wikimedia.org/wikipedia/commons/thumb/c/c1/Yaw_Axis_Corrected.svg/639px-Yaw_Axis_Corrected.svg.png)

For the osc commands, all angles are expected to be **radians**. You can provide an additional argument to choose the way you'd like to send angles: the rotation mode.

1. default, 0 or no rotation mode provided: you send the angles as euclidian rotation
2. rotation mode set to 1: you send the angles as euler rotation in the order: roll, pitch, yaw

Any other rotation mode is ignored (with a warning).

## Error management
### Errors
Unfortunately it is likely that you drive the robot into impossible or forbidden positions. There are many reasons why the robot has issues, reaching your desired pose. Some of them are:
* The robot can't find a mathematical solution (inverse kinematic) to your desired pose (e.g. the pose is too far for the robot to reach)
* The pose you wish to drive to, is not reacheable (e.g. due to safety limitations)
* The joint angles the robot needs to reach for the desired inverse kinematic are not reachable (e.g. due to safety limitations)

Fortunately we let you know about such events: the pose is not driven to, and the robot holds where it is until you send a pose that works. The corresponding messages are sent to the OSC feedback channel on **port 10000** (at most once per second each):
* \iknosolution
* \posesafetyviolation
* \jointsafetyviolation

If you receive such a message, there is something wrong with the pose you send. You can either try to recover by sending another pose, or move to a predefinded start position by issueing a `\movejoints` command.

### Infos
If the robot is running with a [movejoints](#movejoints) command, we will tell you with these two messages:
* \movejointsstart -> move joints started, will drop future commands
* \movejointsfinished -> move joints finished, will accept future commands

If you sent a `\stop` command, we will let you know when the robot is steady by sending back:

**\stopped**

We will send this every 10 secs to let you know the robot is steady.

## Important changes
### We lowercase OSC commands
:warning: We changed the OSC commands to listen only to lowecase commands.

Till now we implemented two ways of adressing the robot: **joints** and **poses**.


SERVOPOSE :arrow_right: servos the robot by accepting a pose

MOVEJOINTS :arrow_right: moves the robot by accepting jointq's

There could be more...

|   |   |   |
| --- | --- | --- |
|   | **move** | **servo** |
| **pose** |  | servopose |
| **joints** | movejoints | servojoints |