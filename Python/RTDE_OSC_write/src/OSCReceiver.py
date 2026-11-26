import logging

from pythonosc.dispatcher import Dispatcher
from pythonosc.osc_server import BlockingOSCUDPServer

from CommandMailbox import CommandMailbox
from QueueData import QueueData


class OSCReceiver:
    """Receives OSC commands and puts them into the mailbox for the robot loop."""

    def __init__(self, mailbox: CommandMailbox, host: str, port: int) -> None:
        self.mailbox = mailbox

        dispatcher = Dispatcher()
        dispatcher.map("/servopose", self._withValues, QueueData.SERVOPOSE)
        dispatcher.map("/servojoints", self._withValues, QueueData.SERVOJOINTS)
        dispatcher.map("/movejoints", self._withValues, QueueData.MOVEJOINTS)
        dispatcher.map("/stop", self._command, QueueData.STOP)
        dispatcher.map("/teachmode", self._command, QueueData.TEACHMODE)
        dispatcher.set_default_handler(self._unknown)

        self.server = BlockingOSCUDPServer((host, port), dispatcher)
        self.server.timeout = 0.5
        logging.info("Listening for OSC on %s:%s", host, port)

    def _withValues(self, address, fixed, *args):
        key = fixed[0]
        # TouchDesigner can send NILs - ignore such messages
        if any(v is None for v in args):
            logging.debug("Ignored %s with empty values", address)
            return
        self.mailbox.put(key, args)

    def _command(self, address, fixed, *args):
        self.mailbox.put(fixed[0], True)

    def _unknown(self, address, *args):
        logging.debug("Ignored unknown OSC address %s", address)

    def serveWhile(self, keepRunning) -> None:
        """Handles OSC messages as long as keepRunning() returns True."""
        while keepRunning():
            self.server.handle_request()

    def close(self) -> None:
        self.server.server_close()
