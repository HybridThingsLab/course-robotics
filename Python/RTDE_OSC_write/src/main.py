import argparse
import json
import logging
import os
import sys
from pathlib import Path

from CommandMailbox import CommandMailbox
from OSCFeedback import OSCFeedback
from OSCReceiver import OSCReceiver
from RobotController import EXIT_CONNECTION_LOST, RobotController

CONFIG = Path(__file__).resolve().parent.parent / "config.json"  # Python/RTDE_OSC_write/config.json
DEFAULTS = {"max_tool_speed": 0.5, "max_joint_speed": 2.0}


def parseArgs(args):
    parser = argparse.ArgumentParser(description="Control a Universal Robots arm with OSC messages")
    parser.add_argument("--ip", default="127.0.0.1",
                        help="robot IP address (default: 127.0.0.1, the simulator in Docker)")
    parser.add_argument("--driverobot", action="store_true",
                        help="actually move the robot (without it: dry run)")
    parser.add_argument("--frequency", type=float, default=500.0,
                        help="control loop frequency in Hz (default: 500). If the computer can't keep up "
                             "(see --showrate), try 125")
    parser.add_argument("--oschost", default="127.0.0.1",
                        help="address to listen for OSC on; 0.0.0.0 accepts commands from other "
                             "computers in the network (default: 127.0.0.1, this computer only)")
    parser.add_argument("--oscport", type=int, default=10001,
                        help="port to listen for OSC commands on (default: 10001)")
    parser.add_argument("--feedbackhost", default="127.0.0.1",
                        help="where OSC feedback is sent to (default: 127.0.0.1)")
    parser.add_argument("--feedbackport", type=int, default=10000,
                        help="port OSC feedback is sent to (default: 10000)")
    parser.add_argument("--showrate", action="store_true",
                        help="show how many times per second the control loop runs")
    parser.add_argument("--locked", action="store_true",
                        help="ignore all commands until the first /stop (robot.py uses this after "
                             "the connection to the robot was lost)")
    parser.add_argument("--log", choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"], default="INFO")
    return parser.parse_args(args)


def readConfig():
    """The speed limits from config.json; the defaults for anything that is not set there."""
    config = dict(DEFAULTS)
    if CONFIG.exists():
        try:
            loaded = json.loads(CONFIG.read_text(encoding="utf-8"))
            if not isinstance(loaded, dict):
                raise ValueError("it has to be { ... }")
        except ValueError as error:
            raise SystemExit(f"{CONFIG.name} can't be read ({error}).\n"
                             f'It should look like this: {{ "max_tool_speed": 0.5, "max_joint_speed": 2.0 }}')
        config.update(loaded)
    for key in DEFAULTS:
        value = config[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
            raise SystemExit(f'{CONFIG.name}: "{key}" has to be a number above 0, not {value!r}')
    return config


def main(args):
    options = parseArgs(args)
    logging.basicConfig(level=getattr(logging, options.log), format="%(levelname)s: %(message)s")

    config = readConfig()

    mailbox = CommandMailbox()
    feedback = OSCFeedback(options.feedbackhost, options.feedbackport)
    try:
        oscReceiver = OSCReceiver(mailbox, options.oschost, options.oscport)
    except OSError as error:
        logging.error("Can't receive OSC on port %s: %s", options.oscport, error)
        logging.error("Is robot control already running, e.g. in another window? Stop it there with Ctrl+C.")
        return 1

    try:
        robotController = RobotController(mailbox, feedback, options.ip, options.frequency, options.driverobot,
                                          config["max_tool_speed"], config["max_joint_speed"], options.showrate,
                                          options.locked)
    except RuntimeError as error:
        oscReceiver.close()
        logging.error("Could not connect to the robot at %s: %s", options.ip, error)
        logging.error("Is the robot (or the simulator) on, and the IP right? The real robot has to be in Remote mode.")
        return 1
    if options.locked:
        oscReceiver.discardWaiting()  # a /stop sent while connecting must not unlock the robot
    robotController.startRobotControl()

    try:
        # Runs until Ctrl+C, or until the robot loop ends (for example after an error)
        oscReceiver.serveWhile(robotController.is_alive)
    except KeyboardInterrupt:
        pass
    finally:
        robotController.cancel()
        robotController.join(timeout=5)
        oscReceiver.close()
        if robotController.connectionLost:
            logging.error("Started on its own? Start robot control again when the robot is back.")
            logging.shutdown()
            sys.stdout.flush()
            # end right away: ur_rtde's threads on the broken connection can block a normal exit
            os._exit(EXIT_CONNECTION_LOST)
        print("Sänk you for trävelling wif oh äs si - teik kähr änd gut bei")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
