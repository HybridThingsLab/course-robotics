import argparse
import logging
import sys
import time

from OSCSender import OSCSender
from RobotReader import RobotReader


def parseArgs(args):
    parser = argparse.ArgumentParser(description="Read joint positions and TCP pose from a Universal Robots arm and send them as OSC")
    parser.add_argument("--ip", default="127.0.0.1",
                        help="robot IP address (default: 127.0.0.1, the simulator in Docker)")
    parser.add_argument("--rate", type=float, default=60.0,
                        help="how often the data is sent, per second (default: 60)")
    parser.add_argument("--oschost", default="127.0.0.1",
                        help="where the OSC data is sent to (default: 127.0.0.1, this computer)")
    parser.add_argument("--oscport", type=int, default=10002,
                        help="port the OSC data is sent to (default: 10002)")
    parser.add_argument("--log", choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"], default="INFO")
    parsed = parser.parse_args(args)
    if not 0 < parsed.rate <= 500:
        parser.error("--rate must be between 0 and 500")
    return parsed


def main(args):
    options = parseArgs(args)
    logging.basicConfig(level=getattr(logging, options.log), format="%(levelname)s: %(message)s")

    # receive a bit faster than we send, so every message carries fresh data
    try:
        robotReader = RobotReader(options.ip, frequency=min(500.0, max(125.0, 2 * options.rate)))
    except RuntimeError as error:
        logging.error("Could not connect to the robot at %s: %s", options.ip, error)
        logging.error("Is the robot (or the simulator) on, and the IP right?")
        return 1
    except KeyboardInterrupt:
        return 0  # stopped while connecting
    oscSender = OSCSender(options.oschost, options.oscport)
    logging.info("Sending robot data %s times per second - stop with Ctrl+C", options.rate)

    period = 1.0 / options.rate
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
