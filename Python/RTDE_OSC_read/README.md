# Get data from a Universal Robot UR
Reads data from the robot, by default the joint positions and the tool pose, and sends it as OSC (Open Sound Control), for example to visualize or record the robot's movement in TouchDesigner.

:robot: Tested with a UR5e and the simulator (URSim) in Docker

## Start
Set up Python once with `setup.command` / `setup.bat` in the project folder (see the main README). Then, in the project folder:

```bash
source .venv/bin/activate
cd Python/RTDE_OSC_read/src
python main.py                        # simulator on this computer
python main.py --ip 192.168.0.10      # real robot (its IP: burger menu > About on the teach pendant)
```

Stop with **Ctrl+C**. If the connection to the robot is lost, the script keeps trying to reconnect, once per second.

### Options
* `--ip` robot IP address (default `127.0.0.1`, the simulator in Docker)
* `--rate` how often the data is sent, per second (default: `rate` in config.json, else **60**)
* `--oschost` where the data is sent to (default `127.0.0.1`, this computer)
* `--oscport` port the data is sent to (default **10002**)
* `--log DEBUG` for more output
* `python main.py --help` lists everything

## Choose the data: config.json
[config.json](config.json) in this folder sets what is sent and how often:

```json
{
    "rate": 60,
    "data": ["actualQ", "actualTCPPose"]
}
```

* `"data"`: the names from the table below, e.g. `["actualQ", "actualQd", "robotMode"]`, or `"all"` for everything
* `"rate"`: updates per second (up to 500); `--rate` in the terminal overrides it
* the script reads the file when it starts: restart it after a change (Ctrl+C, then start again)
* a misspelled name stops the script with a hint, e.g. `unknown data "robotmode" - did you mean "robotMode"?`

Only send what you need: `"all"` is 141 values per update, and each becomes a channel in TouchDesigner.

## OSC messages
Every update is one OSC bundle with one message per value, sent to **port 10002**. The address is `/ur5e/<name>` for one value, and `/ur5e/<name>/0`, `/1`, ... for several values. The default data:

| Address | Value |
| --- | --- |
| `/ur5e/actualQ/0` … `/ur5e/actualQ/5` | actual joint positions j0 … j5, in radians |
| `/ur5e/actualTCPPose/0` … `/ur5e/actualTCPPose/2` | tool center point position X, Y, Z, in meters, seen from the base |
| `/ur5e/actualTCPPose/3` … `/ur5e/actualTCPPose/5` | tool center point rotation rX, rY, rZ (rotation vector), in radians |

### All data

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

RTDE_OSC_write uses other ports (commands on 10001, feedback to 10000), so both scripts can run at the same time.
