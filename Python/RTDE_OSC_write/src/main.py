import argparse
import logging
import sys

from CommandMailbox import CommandMailbox
from OSCFeedback import OSCFeedback
from OSCReceiver import OSCReceiver
from RobotController import RobotController


def parseArgs(args):
    parser = argparse.ArgumentParser(description="Control a Universal Robots arm with OSC messages")
    parser.add_argument("--ip", default="127.0.0.1",
                        help="robot IP address (default: 127.0.0.1, the simulator in Docker)")
    parser.add_argument("--driverobot", action="store_true",
                        help="actually move the robot (without it: dry run)")
    parser.add_argument("--docker", action="store_true",
                        help="simulator in Docker: runs the control loop at 125 Hz instead of 500 Hz")
    parser.add_argument("--frequency", type=float,
                        help="control loop frequency in Hz (default: 500, or 125 with --docker)")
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
    parser.add_argument("--log", choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"], default="INFO")
    parsed = parser.parse_args(args)
    if parsed.frequency is None:
        parsed.frequency = 125.0 if parsed.docker else 500.0
    return parsed


def main(args):
    options = parseArgs(args)
    logging.basicConfig(level=getattr(logging, options.log), format="%(levelname)s: %(message)s")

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
                                          options.showrate)
    except RuntimeError as error:
        oscReceiver.close()
        logging.error("Could not connect to the robot at %s: %s", options.ip, error)
        logging.error("Is the robot (or the simulator) on, and the IP right? The real robot has to be in Remote mode.")
        return 1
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
        print("Sänk you for trävelling wif oh äs si - teik kähr änd gut bei")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
