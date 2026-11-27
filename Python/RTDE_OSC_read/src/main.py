import argparse
import difflib
import json
import logging
import sys
import time
from pathlib import Path

from OSCSender import OSCSender
from RobotReader import ALL_DATA, RobotReader

CONFIG = Path(__file__).resolve().parent.parent / "config.json"  # Python/RTDE_OSC_read/config.json
DEFAULTS = {"rate": 60, "data": ["actualQ", "actualTCPPose"]}


def parseArgs(args):
    parser = argparse.ArgumentParser(description="Read data from a Universal Robots arm and send it as OSC (what: config.json)")
    parser.add_argument("--ip", default="127.0.0.1",
                        help="robot IP address (default: 127.0.0.1, the simulator in Docker)")
    parser.add_argument("--rate", type=float,
                        help="how often the data is sent, per second (default: rate in config.json, else 60)")
    parser.add_argument("--oschost", default="127.0.0.1",
                        help="where the OSC data is sent to (default: 127.0.0.1, this computer)")
    parser.add_argument("--oscport", type=int, default=10002,
                        help="port the OSC data is sent to (default: 10002)")
    parser.add_argument("--log", choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"], default="INFO")
    return parser.parse_args(args)


def readConfig():
    """rate and data from config.json; the defaults for anything that is not set there."""
    config = dict(DEFAULTS)
    if CONFIG.exists():
        try:
            loaded = json.loads(CONFIG.read_text(encoding="utf-8"))
            if not isinstance(loaded, dict):
                raise ValueError("it has to be { ... }")
        except ValueError as error:
            raise SystemExit(f"{CONFIG.name} can't be read ({error}).\n"
                             f'It should look like this: {{ "rate": 60, "data": ["actualQ", "actualTCPPose"] }}')
        config.update(loaded)

    data = config["data"]
    if data == "all" or data == ["all"]:
        data = list(ALL_DATA)
    if isinstance(data, str):
        data = [data]
    if not isinstance(data, list) or not data:
        raise SystemExit(f'{CONFIG.name}: "data" has to be a list like ["actualQ", "actualTCPPose"], or "all"')
    unknown = [name for name in data if name not in ALL_DATA]
    for name in unknown:
        close = difflib.get_close_matches(str(name), ALL_DATA, n=1)
        hint = f' - did you mean "{close[0]}"?' if close else ""
        logging.error('%s: unknown data "%s"%s', CONFIG.name, name, hint)
    if unknown:
        raise SystemExit("Possible data: " + ", ".join(ALL_DATA))
    config["data"] = list(dict.fromkeys(data))  # without duplicates, in the given order
    return config


def main(args):
    options = parseArgs(args)
    logging.basicConfig(level=getattr(logging, options.log), format="%(levelname)s: %(message)s")
    config = readConfig()
    rate = options.rate if options.rate is not None else config["rate"]
    if not isinstance(rate, (int, float)) or not 0 < rate <= 500:
        logging.error("The rate has to be a number between 0 and 500, not %r", rate)
        return 1

    # receive a bit faster than we send, so every message carries fresh data
    try:
        robotReader = RobotReader(options.ip, frequency=min(500.0, max(125.0, 2 * rate)), names=config["data"])
    except RuntimeError as error:
        logging.error("Could not connect to the robot at %s: %s", options.ip, error)
        logging.error("Is the robot (or the simulator) on, and the IP right?")
        return 1
    except KeyboardInterrupt:
        return 0  # stopped while connecting
    oscSender = OSCSender(options.oschost, options.oscport)
    logging.info("Sending %s", ", ".join(config["data"]))
    logging.info("Sending robot data %s times per second - stop with Ctrl+C", rate)

    period = 1.0 / rate
    nextTime = time.monotonic()
    try:
        while True:
            data = robotReader.readData()
            if data is not None:
                oscSender.sendData(data)

            # steady rate: the time for reading and sending is part of the period
            nextTime += period
            delay = nextTime - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            else:
                nextTime = time.monotonic()  # fell behind: don't try to catch up
    except KeyboardInterrupt:
        pass
    finally:
        robotReader.disconnect()
        logging.info("Disconnected")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
