# RTDE_OSC_read: changes (2026)

A review and rework of the robot → OSC script. Tested against the UR5e simulator (URSim 5.20 in Docker), **not yet on the real robot**. The OSC messages are unchanged: same addresses, same port (10002), so existing TouchDesigner, Processing and p5.js patches keep working.

## Bugs fixed

| Problem | Before | Now |
| --- | --- | --- |
| Every value sent twice | The bundle was added into itself as a sub-bundle, so all 12 messages arrived twice | Each value arrives once per update |
| Lost connection | "Could not fetch data", then a crash with a `TypeError` | The script keeps running and reconnects once per second. Tested by pausing the simulator for 6 s |
| Only startable from `src` | `config.json` was opened relative to the current folder | No config file needed; `python Python/RTDE_OSC_read/src/main.py` works from anywhere |

## Performance

| Problem | Before | Now |
| --- | --- | --- |
| Low, drifting rate | Fixed 10 updates/s, slightly fewer because reading and sending time was added on top | Default 60/s, steady (measured: 60.1/s with the simulator), adjustable with `--rate` |
| Unneeded data | The robot sent all RTDE data at 500 Hz, of which two values were used | Only `actual_q` and `actual_TCP_pose`, at 2× the send rate (at least 125 Hz) |
| Unneeded complexity | `asyncio` for a simple timed loop | A plain loop |

## Usability

- **Options instead of config.json** (it is removed; `read_freq` and `registered_data` in it were never used):
  - `--ip` robot IP (default `127.0.0.1`, the simulator), same as RTDE_OSC_write
  - `--rate` updates per second (default 60)
  - `--oschost`, `--oscport` where the data is sent (default `127.0.0.1:10002`)
  - `--log`, and `python main.py --help` lists everything
- **Ctrl+C** ends cleanly and disconnects, without a traceback.
- **README rewritten**: it described a publisher/observer pattern with a queue, an ExpertSleepers FH-2 MIDI output, port 10000 and a message format with six values per message, none of which match the code. It now lists the real messages and port.

## Run

```bash
source .venv/bin/activate
cd Python/RTDE_OSC_read/src
python main.py                        # simulator on this computer
python main.py --ip 192.168.0.10      # real robot
```
