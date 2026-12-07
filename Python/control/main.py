import argparse
import logging
import os
import sys
from pathlib import Path

from CommandMailbox import CommandMailbox
from OSCFeedback import OSCFeedback
from OSCReceiver import OSCReceiver
from RobotController import EXIT_CONNECTION_LOST, RobotController

sys.path.append(str(Path(__file__).resolve().parents[1]))  # the Python folder, for settings.py
import settings


def parseArgs(args):
    parser = argparse.ArgumentParser(description="Control a Universal Robots arm with OSC messages")
    parser.add_argument("--ip", help="robot IP address (default: the robot chosen in config.json)")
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
                        help="show how many times per second the control loop runs "
                             "(also: show_rate in config.json)")
    parser.add_argument("--locked", action="store_true",
                        help="ignore all commands until the first /stop (robot.py uses this after "
                             "the connection to the robot was lost)")
    parser.add_argument("--log", choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"], default="INFO")
    return parser.parse_args(args)


def main(args):
    options = parseArgs(args)
    logging.basicConfig(level=getattr(logging, options.log), format="%(levelname)s: %(message)s")

    config = settings.load()
    ip = options.ip or config["robot_ip"]

    mailbox = CommandMailbox()
    feedback = OSCFeedback(options.feedbackhost, options.feedbackport)
    try:
        oscReceiver = OSCReceiver(mailbox, options.oschost, options.oscport)
    except OSError as error:
        logging.error("Can't receive OSC on port %s: %s", options.oscport, error)
        logging.error("Is robot control already running, e.g. in another window? Stop it there with Ctrl+C.")
        return 1

    try:
        robotController = RobotController(mailbox, feedback, ip, options.frequency, options.driverobot,
                                          config["max_tool_speed"], config["max_joint_speed"],
                                          options.showrate or config["show_rate"], options.locked)
    except KeyboardInterrupt:
        oscReceiver.close()
        return 0  # stopped while connecting
    except RuntimeError as error:
        oscReceiver.close()
        logging.error("Could not connect to the robot at %s: %s", ip, error)
        logging.error("Is the robot (or the simulator) on, and the IP right? The real robot has to be in Remote mode.")
        return 1
    # commands sent while connecting are outdated: an old /movejoints must not run now, and
    # an old /stop must not unlock the robot
    oscReceiver.discardWaiting()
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
