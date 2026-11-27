# RTDE_OSC_read: changes (2026)

A review and rework of the robot → OSC script. Tested against the UR5e simulator (URSim 5.20 in Docker), **not yet on the real robot**. With the default config.json the OSC messages are unchanged: same addresses, same port (10002), so existing TouchDesigner, Processing and p5.js patches keep working.

## Bugs fixed

| Problem | Before | Now |
| --- | --- | --- |
| Every value sent twice | The bundle was added into itself as a sub-bundle, so all 12 messages arrived twice | Each value arrives once per update |
| Lost connection | "Could not fetch data", then a crash with a `TypeError` | The script keeps running and reconnects once per second. Tested by pausing the simulator for 6 s |
| Only startable from `src` | `config.json` was opened relative to the current folder | `config.json` is found next to the README; `python Python/RTDE_OSC_read/src/main.py` works from anywhere |

## Performance

| Problem | Before | Now |
| --- | --- | --- |
| Low, drifting rate | Fixed 10 updates/s, slightly fewer because reading and sending time was added on top | Default 60/s, steady (measured: 60.1/s with the simulator), adjustable with `--rate` |
| Unneeded load | The robot sent all RTDE data at 500 Hz, of which two values were used | Robot data at 2× the send rate (at least 125 Hz); only the data chosen in `config.json` is sent on as OSC |
| Unneeded complexity | `asyncio` for a simple timed loop | A plain loop |

## Usability

- **config.json now works** (moved from `src` to `Python/RTDE_OSC_read`). Before, only the IP in it was used; `read_freq` and `registered_data` were ignored. Now:
  - `"data"`: which of 42 values are sent, or `"all"`; misspelled names stop the script with a "did you mean" hint
  - `"rate"`: updates per second (default 60)
  - the robot IP is no longer in it: it comes from `--ip`, which the launcher fills from the `config.json` in the project folder
- **Options:**
  - `--ip` robot IP (default `127.0.0.1`, the simulator), same as RTDE_OSC_write
  - `--rate` updates per second, overrides config.json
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
