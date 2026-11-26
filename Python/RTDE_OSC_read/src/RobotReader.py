import logging
import time

from rtde_receive import RTDEReceiveInterface


class RobotReader:
    """Reads joint positions and the TCP pose from the robot, and reconnects when the
    connection is lost."""

    VARIABLES = ["actual_q", "actual_TCP_pose"]  # only what is sent on
    RECONNECT_INTERVAL = 1.0  # seconds

    def __init__(self, robotIp: str, frequency: float) -> None:
        self.robotIp = robotIp
        logging.info("Connecting to robot %s", robotIp)
        self.rtde_r = RTDEReceiveInterface(robotIp, frequency, self.VARIABLES)
        self._lastReconnect = 0.0
        logging.info("connected!")

    def readData(self):
        """Returns {"actualQ": [...], "actualTCPPose": [...]}, or None while not connected."""
        if not self.rtde_r.isConnected():
            self._reconnect()
            return None
        return {"actualQ": self.rtde_r.getActualQ(), "actualTCPPose": self.rtde_r.getActualTCPPose()}

    def _reconnect(self) -> None:
        now = time.monotonic()
        if now - self._lastReconnect < self.RECONNECT_INTERVAL:
            return
        self._lastReconnect = now
        logging.warning("Connection to robot %s lost - reconnecting ...", self.robotIp)
        try:
            if self.rtde_r.reconnect():
                logging.info("Reconnected")
        except RuntimeError as error:
            logging.debug("Reconnect failed: %s", error)

    def disconnect(self) -> None:
        self.rtde_r.disconnect()
