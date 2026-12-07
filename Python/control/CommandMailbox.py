from collections import OrderedDict
from threading import Lock

from QueueData import QueueData


class CommandMailbox:
    """Hands OSC commands from the OSC thread to the robot loop.

    - /stop always wins: it is never dropped and is taken before anything else.
    - For every other command only the newest message is kept, so a fast servo stream
      never makes the robot follow outdated targets, and one-off commands (teachmode,
      movejoints) are not lost behind a stream.
    """

    def __init__(self) -> None:
        self._lock = Lock()
        self._stop = False
        self._latest = OrderedDict()

    def put(self, key: QueueData, value) -> None:
        with self._lock:
            if key == QueueData.STOP:
                self._stop = True
                self._latest.clear()
                return
            self._latest.pop(key, None)  # re-insert so the order follows arrival
            self._latest[key] = value

    def take(self):
        """Returns {key: value} for the next command, or None if there is none."""
        with self._lock:
            if self._stop:
                self._stop = False
                return {QueueData.STOP: True}
            if not self._latest:
                return None
            key, value = self._latest.popitem(last=False)
            return {key: value}

    def clear(self) -> None:
        """Drops waiting commands, but never a pending stop."""
        with self._lock:
            self._latest.clear()

    def discardAll(self) -> None:
        """Drops everything, also a pending stop. Only for when the robot is stopped and
        locked: an old /stop must not unlock it."""
        with self._lock:
            self._stop = False
            self._latest.clear()
