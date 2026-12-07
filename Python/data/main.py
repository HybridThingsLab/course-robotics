import argparse
import difflib
import logging
import sys
import time
from pathlib import Path

from OSCSender import OSCSender
from RobotReader import ALL_DATA, RobotReader

sys.path.append(str(Path(__file__).resolve().parents[1]))  # the Python folder, for settings.py
import settings


def parseArgs(args):
    parser = argparse.ArgumentParser(description="Read data from a Universal Robots arm and send it as OSC (what: config.json)")
    parser.add_argument("--ip", help="robot IP address (default: the robot chosen in config.json)")
    parser.add_argument("--rate", type=float,
                        help="how often the data is sent, per second (default: data_rate in config.json)")
    parser.add_argument("--oschost", default="127.0.0.1",
                        help="where the OSC data is sent to (default: 127.0.0.1, this computer)")
    parser.add_argument("--oscport", type=int, default=10002,
                        help="port the OSC data is sent to (default: 10002)")
    parser.add_argument("--log", choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"], default="INFO")
    return parser.parse_args(args)


def chooseData(data):
    """The names to send, from "data" in config.json: a list, one name or "all"."""
    if data == "all" or data == ["all"]:
        return list(ALL_DATA)
    if isinstance(data, str):
        data = [data]
    if not isinstance(data, list) or not data:
        settings.stop('"data" has to be a list like ["actualQ", "actualTCPPose"], or "all"')
    for name in data:
        if name not in ALL_DATA:
            close = difflib.get_close_matches(str(name), ALL_DATA, n=1)
            hint = f' - did you mean "{close[0]}"?' if close else ""
            settings.stop(f'unknown data "{name}"{hint}\nPossible data: ' + ", ".join(ALL_DATA))
    return list(dict.fromkeys(data))  # without duplicates, in the given order


def main(args):
    options = parseArgs(args)
    logging.basicConfig(level=getattr(logging, options.log), format="%(levelname)s: %(message)s")
    config = settings.load()
    ip = options.ip or config["robot_ip"]
    names = chooseData(config["data"])
    rate = options.rate if options.rate is not None else config["data_rate"]
    if not 0 < rate <= 500:
        logging.error("The rate has to be a number between 0 and 500, not %r", rate)
        return 1

    # receive a bit faster than we send, so every message carries fresh data
    try:
        robotReader = RobotReader(ip, frequency=min(500.0, max(125.0, 2 * rate)), names=names)
    except RuntimeError as error:
        logging.error("Could not connect to the robot at %s: %s", ip, error)
        logging.error("Is the robot (or the simulator) on, and the IP right?")
        return 1
    except KeyboardInterrupt:
        return 0  # stopped while connecting
    oscSender = OSCSender(options.oschost, options.oscport)
    logging.info("Sending %s", ", ".join(names))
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
