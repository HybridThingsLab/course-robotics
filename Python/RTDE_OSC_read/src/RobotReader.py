import logging
import time

from rtde_receive import RTDEReceiveInterface

# Everything that can be read and sent. The name is also the OSC address: /ur5e/<name>
# (one value) or /ur5e/<name>/0, /1, ... (several values, e.g. one per joint).
ALL_DATA = (
    "actualQ", "actualQd", "actualCurrent", "actualJointVoltage", "jointTemperatures", "jointMode",
    "jointControlOutput",
    "actualTCPPose", "actualTCPSpeed", "actualTCPForce", "actualToolAccelerometer", "ftRawWrench",
    "targetQ", "targetQd", "targetQdd", "targetCurrent", "targetMoment", "targetTCPPose", "targetTCPSpeed",
    "actualMomentum", "actualMainVoltage", "actualRobotVoltage", "actualRobotCurrent", "actualExecutionTime",
    "robotMode", "robotStatus", "safetyMode", "safetyStatusBits", "runtimeState",
    "speedScaling", "speedScalingCombined", "targetSpeedFraction",
    "actualDigitalInputBits", "actualDigitalOutputBits",
    "standardAnalogInput0", "standardAnalogInput1", "standardAnalogOutput0", "standardAnalogOutput1",
    "payload", "payloadCog", "payloadInertia",
    "timestamp",
)


class RobotReader:
    """Reads the chosen data from the robot, and reconnects when the connection is lost."""

    RECONNECT_INTERVAL = 1.0  # seconds

    def __init__(self, robotIp: str, frequency: float, names) -> None:
        self.robotIp = robotIp
        # each name maps to its getter: "actualQ" -> rtde_r.getActualQ
        self._getterNames = {name: "get" + name[0].upper() + name[1:] for name in names}
        logging.info("Connecting to robot %s", robotIp)
        # no variable list: the robot sends everything, we pick what is needed
        self.rtde_r = RTDEReceiveInterface(robotIp, frequency)
        self._getters = {name: getattr(self.rtde_r, getter) for name, getter in self._getterNames.items()}
        self._lastReconnect = 0.0
        logging.info("connected!")

    def readData(self):
        """Returns {name: value or list of values}, or None while not connected."""
        if not self.rtde_r.isConnected():
            self._reconnect()
            return None
        return {name: getter() for name, getter in self._getters.items()}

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
