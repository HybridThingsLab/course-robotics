import logging
import time

from pythonosc.udp_client import SimpleUDPClient

from FeedbackMessage import FeedbackMessage

ADDRESSES = {
    FeedbackMessage.IKNOSOLUTION: "/iknosolution",
    FeedbackMessage.POSESAFETYVIOLATION: "/posesafetyviolation",
    FeedbackMessage.JOINTSAFETYVIOLATION: "/jointsafetyviolation",
    FeedbackMessage.MOVEJOINTSSTART: "/movejointsstart",
    FeedbackMessage.MOVEJOINTSFINISHED: "/movejointsfinished",
    FeedbackMessage.STOPPED: "/stopped",
    FeedbackMessage.ROBOTNOTREADY: "/robotnotready",
    FeedbackMessage.ROBOTREADY: "/robotready",
    FeedbackMessage.ROBOTLOCKED: "/robotlocked",
}

# Minimum seconds between two messages of the same kind, so a pose that keeps
# violating a limit does not flood the receiver with hundreds of messages a second.
MIN_INTERVAL = {
    FeedbackMessage.IKNOSOLUTION: 1.0,
    FeedbackMessage.POSESAFETYVIOLATION: 1.0,
    FeedbackMessage.JOINTSAFETYVIOLATION: 1.0,
    FeedbackMessage.STOPPED: 10.0,
    FeedbackMessage.ROBOTNOTREADY: 1.0,
    FeedbackMessage.ROBOTLOCKED: 1.0,
}


class OSCFeedback:
    def __init__(self, host: str, port: int) -> None:
        self.osc = SimpleUDPClient(host, port)
        self.lastSent = {}
        logging.info("Sending OSC feedback to %s:%s", host, port)

    def resetThrottle(self, msg: FeedbackMessage) -> None:
        """The next message of this kind is sent right away."""
        self.lastSent.pop(msg, None)

    def send(self, msg: FeedbackMessage, args=None) -> None:
        now = time.monotonic()
        interval = MIN_INTERVAL.get(msg, 0)
        if interval and now - self.lastSent.get(msg, -interval) < interval:
            return
        self.lastSent[msg] = now

        self.osc.send_message(ADDRESSES[msg], args if args is not None else [])
        if msg in (FeedbackMessage.IKNOSOLUTION, FeedbackMessage.POSESAFETYVIOLATION,
                   FeedbackMessage.JOINTSAFETYVIOLATION):
            logging.warning("Feedback sent: %s", ADDRESSES[msg])
        elif msg in (FeedbackMessage.ROBOTNOTREADY, FeedbackMessage.ROBOTLOCKED):
            logging.debug("Feedback sent: %s %s", ADDRESSES[msg], args)  # the controller logs these once
        else:
            logging.info("Feedback sent: %s", ADDRESSES[msg])
