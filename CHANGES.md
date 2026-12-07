# Changes in 2026

A rework of the Python scripts, compared to the version of 2025. Everything was tested with the UR5e simulator (URSim 5.20 in Docker), but **not yet on the real robot**: test there first with reduced speed.

OSC ports and messages are the same, so existing TouchDesigner, Processing and p5.js patches keep working.

## Overview
- **One file to start:** `start.command` / `start.bat` installs what is needed and starts the simulator, robot control and robot data.
- **One file for all settings:** `config.json`. No more editing source files. Comments with `//` are allowed.
- **New names:** `Python/RTDE_OSC_write` is now `Python/control`, `Python/RTDE_OSC_read` is now `Python/data`. One README and one CHANGES file in the project folder.

# Robot control (before: RTDE_OSC_write)

## Bugs fixed

| Problem | Effect before | Fix |
| --- | --- | --- |
| `/servopose` with 6 values (the README example) never set a pose | The pose stayed empty, the next safety check crashed and the robot loop died, while the OSC server kept running as if everything were fine | 6 values are now accepted (rotation mode 0); malformed messages are ignored with a warning |
| `/servopose` ignored the dry run | The robot moved even without `--driverobot` | servoJ is only sent with `--driverobot`. Tested: in a dry run the robot does not move |
| RPY rotation mode with zero rotation (roll = pitch = yaw = 0) or 180° | Division by zero, crash. Rounding could also make `acos` fail | New conversion that handles 0° and 180°. Checked against 2000 random angles (error < 1e-9) |

## Safety

| Problem | Before | Now |
| --- | --- | --- |
| `/stop` could be lost | The queue held one message and dropped new ones when full, including `/stop` | New `CommandMailbox`: `/stop` is never dropped and is always handled first |
| Outdated targets | A full queue dropped the newest servo pose and kept an old one | Only the newest message of each kind is kept |
| `/movejoints` could not be stopped | `moveJ` blocked the whole loop until the robot arrived | `moveJ` runs asynchronously; `/stop` interrupts it with `stopJ`. Tested: the robot stops partway |
| `/servojoints` had no safety check | Joint targets were sent unchecked | Each new target is checked against the joint safety limits |
| No speed limit for jumps | A target far away from the robot, e.g. after switching on or when a patch jumps, was driven to as fast as `servoJ` and the controller allowed | Speed limit in `config.json` (default tool 0.5 m/s, joints 2 rad/s). `/servopose` and `/servojoints` move in limited steps towards the target, starting from the robot's actual position; a `/movejoints` speed above the limit is lowered. Tested in the simulator with 0.25 m/s: commanded 0.250 m/s, measured 0.26 m/s in real time |
| Protective stop, emergency stop, power off | The next robot command raised an error, the robot loop ended and the script had to be restarted | The loop checks every cycle whether the robot can be controlled (5 values the receive interface already has: ~0.5 µs, no round trip). If not, it switches to stop mode, sends `/robotnotready reason` once per second and waits. When the cause is fixed on the teach pendant, it restarts the control script itself, sends `/robotready` and continues in stop mode, locked (see next row). It never clears a stop by itself. Tested in the simulator: protective stop and power off/on |
| Robot starts by itself after a stop | A patch that keeps sending (LFO, MIDI, recorder, ...) moved the robot the moment the stop was cleared on the teach pendant, with somebody still next to it | The robot is locked after a protective stop, power off or lost connection: all commands are ignored until a `/stop` that is sent after the robot is ready; `/robotlocked` once per second. No new command, so existing patches work unchanged. Tested in the simulator with a patch that never stops sending: 37 mm of movement without the lock, 0.00 mm with it |
| Connection lost | The script hung or ended with an error | ur_rtde 1.6.6 can't repair a lost control connection in the same process (its reconnect never finishes; a second reconnect crashed the process in a test). So the script ends right away with exit code 3, and `robot.py` (start.command) starts it again as soon as the robot answers on port 30004. Tested: simulator frozen for 8 s, robot control was back 2 s later |
| Speed limit could be switched off by a typo | Any number was accepted in `config.json`, e.g. 20 m/s | Highest values fixed in the code (`Python/settings.py`): tool 1.0 m/s, joints 3.0 rad/s. A higher value stops the script with a hint |
| Old commands after connecting | Commands sent while the script was connecting ran as soon as it was connected | They are thrown away |
| Network access | (only localhost) | Still localhost by default; `--oschost 0.0.0.0` opens it to the network on purpose, so nobody else in the network can move the arm by accident |

## Performance

| Problem | Before | Now |
| --- | --- | --- |
| Too many controller round trips | servopose ran 5 queries to the controller every cycle (safety, IK twice, IK, joint limits), even when the pose had not changed. In Docker each query takes about 17 ms | Each new pose is checked once; between new poses only servoJ is sent |
| Same pose checked again and again | Patches send the same pose every frame while they stand still; every copy was checked again (4 round trips). In Docker the loop dropped to 19-57 cycles/s | A valid target that has not changed is not checked again: ~430 of 500 cycles/s. Invalid targets are still checked, so their feedback keeps coming |
| Queries cancel servo motion | A query sent right after `servoJ` cancels the motion in the simulator. This is most likely why the old code needed `time.sleep(0.01)` with `--docker` | After a `servoJ` the script waits two cycles before the next check. The sleep is gone |
| Busy loops | STOP and TEACHMODE ran without pause (one CPU core at 100 %); after a safety violation the loop skipped its timing too | One timed loop (`initPeriod`/`waitPeriod`) for all states |
| `isSteady()` is a round trip | In STOP the loop ran at only ~59 cycles/s in Docker | "Steady" is computed from the joint speeds of the receive interface: ~113 of 125 cycles/s, ~435 of 500 cycles/s |
| Feedback flood | A pose that kept violating a limit sent ~500 OSC messages and log warnings per second | Error feedback at most once per second; `/stopped` right after stopping, then every 10 s |
| Console spam | "Loop executed N times" every second, a warning for every feedback | Quiet by default; the loop rate shows with `--log DEBUG` |

`--docker` is no longer needed: the simulator works at 500 Hz. It is removed; if a computer can't keep up, use `--frequency 125` (the same as `--docker` did).

## Usability

- **Ctrl+C** stops the robot, stops the control script and disconnects cleanly. If the robot loop ends with an error, the whole program ends too, instead of the OSC server running on alone.
- **README corrected**: it said commands arrive on port 20000 and feedback goes out on 10001. Correct: commands on **10001**, feedback to **10000**.

## Changes in behaviour

- An invalid rotation mode (not 0 or 1) is ignored with a warning instead of being treated as mode 0.
- New `/movejoints` commands are ignored while a move is running (as the README already described).
- After a pose that is not reachable, the robot holds where it is until a reachable pose arrives.
- In the Docker simulator servopose takes about 15 new poses per second (each check costs ~17 ms there). The real controller should be considerably faster.
- `/servopose` and `/servojoints` follow at most at the speed limit (see the README); a fast patch makes the robot lag behind.
- After the robot was not ready (protective stop, power off, connection lost, ...), it only moves again after a `/stop`. A normal start needs no `/stop`, as before.
- New feedback: `/robotnotready reason`, `/robotready` and `/robotlocked`.

## Code structure

- `main.py`: options, start and clean shutdown
- `CommandMailbox.py` (new): hands commands from the OSC thread to the robot loop, replaces the `Queue`
- `OSCReceiver.py`: one handler for commands with values and one for commands without values (instead of five near-identical ones); unused asyncio code removed
- `OSCFeedback.py`: one shared instance with throttling (each state used to create its own)
- `RobotController.py`: one timed loop, a lookup table instead of a long `match` for the states, clear validation per command
- `states/`: each state only does its own work per cycle and never blocks
- `util/RPYTools.py`: robust rotation conversion
- `util/SpeedLimiter.py` (new): speed limit; UR5e forward kinematics computed locally, so it costs no round trip (60 µs per cycle). Checked against the simulator: same tool position to < 0.001 mm

### How many commands are held: Queue → CommandMailbox

Before, `main.py` created `Queue(maxsize=1)`: one slot for all commands. `OSCReceiver` put with `put(block=False)`; when the slot was full, the error was swallowed (`except: pass`) and the **new** message was lost.

`CommandMailbox` holds at most **one message per command**, so at most 5 at a time (usually 0 or 1, as the robot loop takes one every cycle):

| Command | Held | When a new one arrives |
| --- | --- | --- |
| `/stop` | a flag | never dropped, always taken first, clears all waiting commands |
| `/servopose` | 1 | the newer one replaces the waiting one |
| `/servojoints` | 1 | the newer one replaces the waiting one |
| `/movejoints` | 1 | the newer one replaces the waiting one |
| `/teachmode` | 1 | the newer one replaces the waiting one |

| | Before: `Queue(maxsize=1)` | Now: `CommandMailbox` |
| --- | --- | --- |
| Slot full | the newest message is dropped | the older message of that command is replaced: the newest target wins |
| `/stop` | dropped like any message when the slot is full | can't be dropped, comes before everything else |
| Different commands | share one slot | one slot each: e.g. `/teachmode` is not lost behind a `/servopose` stream |

The queue (or mailbox) only holds a command until the next loop cycle. The target itself is then kept in the state (e.g. the pose in `ServoPoseState`) and sent with `servoJ` every cycle until a new one arrives.

# Robot data (before: RTDE_OSC_read)

## Bugs fixed

| Problem | Before | Now |
| --- | --- | --- |
| Every value sent twice | The bundle was added into itself as a sub-bundle, so all 12 messages arrived twice | Each value arrives once per update |
| Lost connection | "Could not fetch data", then a crash with a `TypeError` | The script keeps running and reconnects once per second. Tested by pausing the simulator for 6 s |
| Only startable from `src` | `config.json` was opened relative to the current folder | `config.json` is found in the project folder; `python Python/data/main.py` works from anywhere |

## Performance

| Problem | Before | Now |
| --- | --- | --- |
| Low, drifting rate | Fixed 10 updates/s, slightly fewer because reading and sending time was added on top | Default 60/s, steady (measured: 60.1/s with the simulator), adjustable with `--rate` |
| Unneeded load | The robot sent all RTDE data at 500 Hz, of which two values were used | Robot data at 2× the send rate (at least 125 Hz); only the data chosen in `config.json` is sent on as OSC |
| Unneeded complexity | `asyncio` for a simple timed loop | A plain loop |

## Usability

- **The configuration now works.** Before, only the IP in it was used; `read_freq` and `registered_data` were ignored. Now `data` and `data_rate` in `config.json` choose what is sent and how often.
- **Ctrl+C** ends cleanly and disconnects, without a traceback.
- **README rewritten**: it described a publisher/observer pattern with a queue, an ExpertSleepers FH-2 MIDI output, port 10000 and a message format with six values per message, none of which match the code. It now lists the real messages and port.
