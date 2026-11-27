# Get data from a Universal Robot UR
Reads the joint positions and the tool pose of the robot and sends them as OSC (Open Sound Control), for example to visualize or record the robot's movement in TouchDesigner.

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
* `--rate` how often the data is sent, per second (default **60**)
* `--oschost` where the data is sent to (default `127.0.0.1`, this computer)
* `--oscport` port the data is sent to (default **10002**)
* `--log DEBUG` for more output
* `python main.py --help` lists everything

## OSC messages
Every update is one OSC bundle with one message per value, sent to **port 10002**:

| Address | Value |
| --- | --- |
| `/ur5e/actualQ/0` … `/ur5e/actualQ/5` | actual joint positions j0 … j5, in radians |
| `/ur5e/actualTCPPose/0` … `/ur5e/actualTCPPose/2` | tool center point position X, Y, Z, in meters, seen from the base |
| `/ur5e/actualTCPPose/3` … `/ur5e/actualTCPPose/5` | tool center point rotation rX, rY, rZ (rotation vector), in radians |

RTDE_OSC_write uses other ports (commands on 10001, feedback to 10000), so both scripts can run at the same time.
