import logging
import time
from threading import Thread

import rtde_control
import rtde_receive

from CommandMailbox import CommandMailbox
from OSCFeedback import OSCFeedback
from QueueData import QueueData
from states.MoveJointsState import MoveJointsState
from states.RobotState import RobotState
from states.RobotStateType import RobotStateType
from states.RotationModeType import RotationModeType
from states.ServoJointsState import ServoJointsState
from states.ServoPoseState import ServoPoseState
from states.StopState import StopState
from states.TeachModeState import TeachModeState
from util.SpeedLimiter import SpeedLimiter, toolPosition


class RobotController(Thread):
    """Runs the robot loop: takes the newest command, updates the state, runs it once per cycle."""

    def __init__(self, mailbox: CommandMailbox, feedback: OSCFeedback, robotIP: str,
                 frequency: float, driveRobot: bool, maxToolSpeed: float, maxJointSpeed: float,
                 showRate: bool = False) -> None:
        super().__init__(name="RobotController")
        self.mailbox = mailbox
        self.feedback = feedback
        self.driveRobot = driveRobot
        self.stopRequest = False
        self.dt = 1.0 / frequency
        self.frequency = frequency
        self.showRate = showRate

        logging.info("Connecting to robot %s (%s Hz)", robotIP, frequency)
        self.rtde_c = rtde_control.RTDEControlInterface(robotIP, frequency)
        self.rtde_r = rtde_receive.RTDEReceiveInterface(robotIP, frequency)

        # one limiter for both servo modes; it knows the tool from the TCP set in PolyScope
        limiter = SpeedLimiter(maxToolSpeed, maxJointSpeed, self.rtde_c.getTCPOffset())
        self._checkKinematics(limiter.tcpOffset)

        args = (self.rtde_r, self.rtde_c, self.driveRobot, self.feedback)
        self.stopState = StopState(RobotStateType.STOP, *args)
        self.servoPoseState = ServoPoseState(RobotStateType.SERVOPOSE, *args, dt=self.dt, limiter=limiter)
        self.servoJointsState = ServoJointsState(RobotStateType.SERVOJOINTS, *args, dt=self.dt, limiter=limiter)
        self.moveJointsState = MoveJointsState(RobotStateType.MOVEJOINTS, *args, maxJointSpeed=maxJointSpeed)
        self.teachModeState = TeachModeState(RobotStateType.TEACHMODE, *args)

        self.statesByCommand = {
            QueueData.STOP: self.stopState,
            QueueData.SERVOPOSE: self.servoPoseState,
            QueueData.SERVOJOINTS: self.servoJointsState,
            QueueData.MOVEJOINTS: self.moveJointsState,
            QueueData.TEACHMODE: self.teachModeState,
        }

        self.previousRunState = None
        self.runState = self.stopState
        self.runState.enter()
        self._lastMismatchWarning = 0.0

        logging.info("connected!")
        logging.info("Speed limit: tool %g m/s, joints %g rad/s (config.json)", maxToolSpeed, maxJointSpeed)
        if not self.driveRobot:
            logging.warning("Dry run: the robot will not move. Start with --driverobot to drive it.")

    def _checkKinematics(self, tcpOffset) -> None:
        """The tool speed limit is computed for a UR5e. Warn if the robot doesn't match."""
        q = self.rtde_r.getActualQ()
        if not any(q):
            return  # no data from the robot yet
        position = toolPosition(q, tcpOffset)
        error = max(abs(a - b) for a, b in zip(position, self.rtde_r.getActualTCPPose()[:3]))
        if error > 0.005:
            logging.warning("This robot doesn't look like a UR5e (tool position differs by %.0f mm): "
                            "the tool speed limit may be wrong. The joint speed limit still works.",
                            error * 1000)

    # --- commands -------------------------------------------------------------------

    def _handleCommand(self) -> None:
        data = self.mailbox.take()
        if data is None:
            return
        key, values = next(iter(data.items()))
        logging.debug("Command %s %s", key, values)

        queuedRunstate = self.statesByCommand[key]

        # Only accept data for the current runstate; switching is possible from STOP,
        # and STOP is possible from everywhere.
        if self.runState is not queuedRunstate:
            if queuedRunstate is self.stopState:
                logging.info("Received stop request - entering stop state")
                self.changeState(self.stopState)
            elif self.runState is self.stopState:
                self.changeState(queuedRunstate)
                logging.info("Changed runstate from %s to %s",
                             self.previousRunState.getStateType(), self.runState.getStateType())
            else:
                now = time.monotonic()
                if now - self._lastMismatchWarning > 1.0:
                    logging.warning("Ignored %s commands while in %s - send /stop first",
                                    queuedRunstate.getStateType().name, self.runState.getStateType().name)
                    self._lastMismatchWarning = now
                return

        match key:
            case QueueData.SERVOPOSE:
                self._setServoPose(values)
            case QueueData.SERVOJOINTS:
                self._setServoJoints(values)
            case QueueData.MOVEJOINTS:
                self._setMoveJoints(values)
            case _:
                pass  # STOP and TEACHMODE carry no data

    def _setServoPose(self, values) -> None:
        if len(values) not in (6, 7):
            logging.warning("servopose needs 6 values (+ optional rotation mode), got %s", len(values))
            return
        try:
            pose = [float(v) for v in values[:6]]
            rotationmode = int(values[6]) if len(values) == 7 else 0
        except (TypeError, ValueError):
            logging.warning("servopose values are not numbers: %s", values)
            return

        match rotationmode:
            case 0:
                self.runState.setRobotPose(pose, RotationModeType.RxRyRz)
            case 1:
                self.runState.setRobotPose(pose, RotationModeType.RPY)
            case _:
                logging.warning("Invalid rotation mode %s (use 0 or 1) - pose ignored", rotationmode)

    def _setServoJoints(self, values) -> None:
        if len(values) != 6:
            logging.warning("servojoints needs 6 values, got %s", len(values))
            return
        try:
            self.runState.setJoints([float(v) for v in values])
        except (TypeError, ValueError):
            logging.warning("servojoints values are not numbers: %s", values)

    def _setMoveJoints(self, values) -> None:
        if len(values) != 8:
            logging.warning("movejoints needs 8 values (6 joints, speed, acceleration), got %s", len(values))
            return
        try:
            numbers = [float(v) for v in values]
        except (TypeError, ValueError):
            logging.warning("movejoints values are not numbers: %s", values)
            return
        self.runState.setJoints(numbers[:6], numbers[6], numbers[7])

    # --- loop -----------------------------------------------------------------------

    def startRobotControl(self) -> None:
        self.start()

    def cancel(self) -> None:
        self.stopRequest = True

    def run(self) -> None:
        logging.info("Robot loop started in state %s", self.runState.getStateType().name)
        cycles = 0
        lastReport = time.monotonic()
        try:
            while not self.stopRequest:
                t_start = self.rtde_c.initPeriod()
                self._handleCommand()
                self.runState.run()
                self.rtde_c.waitPeriod(t_start)

                cycles += 1
                now = time.monotonic()
                if now - lastReport >= 1.0:
                    logging.log(logging.INFO if self.showRate else logging.DEBUG,
                                "Robot loop: %s cycles/s (target %g)", cycles, self.frequency)
                    cycles = 0
                    lastReport = now
        except Exception:
            logging.exception("Robot loop stopped by an error")
        finally:
            self._shutdown()

    def _shutdown(self) -> None:
        try:
            if self.runState is not self.stopState:
                self.changeState(self.stopState)
            self.rtde_c.stopScript()
            self.rtde_c.disconnect()
            self.rtde_r.disconnect()
            logging.info("Robot stopped and disconnected")
        except Exception:
            logging.exception("Could not stop the robot cleanly")

    def changeState(self, newState: RobotState) -> None:
        self.mailbox.clear()
        self.previousRunState = self.runState
        self.runState.leave()
        self.runState = newState
        self.runState.enter()
