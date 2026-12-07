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
from FeedbackMessage import FeedbackMessage
from util.SpeedLimiter import SpeedLimiter, toolPosition

SAFETY_OK = (1, 2)  # safety mode: normal, reduced
ROBOT_RUNNING = 7  # robot mode: powered on, brakes released
SAFETY_MODES = {
    3: "protective stop",
    4: "recovery mode",
    5: "safeguard stop",
    6: "system emergency stop",
    7: "emergency stop",
    8: "safety violation",
    9: "safety fault",
    12: "safeguard stop (automatic mode)",
    13: "three-position enabling stop",
}
RETRY_SECONDS = 2.0  # how often to try to restart the control script
EXIT_CONNECTION_LOST = 3  # exit code: robot.py starts robot control again when the robot is back


class RobotController(Thread):
    """Runs the robot loop: takes the newest command, updates the state, runs it once per cycle."""

    def __init__(self, mailbox: CommandMailbox, feedback: OSCFeedback, robotIP: str,
                 frequency: float, driveRobot: bool, maxToolSpeed: float, maxJointSpeed: float,
                 showRate: bool = False, locked: bool = False) -> None:
        super().__init__(name="RobotController")
        self.mailbox = mailbox
        self.feedback = feedback
        self.driveRobot = driveRobot
        self.stopRequest = False
        self.connectionLost = False
        self.locked = locked  # True: ignore everything until a /stop, see _lock()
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

        if self.locked:
            if key == QueueData.STOP:
                self.locked = False
                self.feedback.resetThrottle(FeedbackMessage.STOPPED)  # confirm with /stopped
                logging.info("Received /stop - robot unlocked, it moves on the next command")
            return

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
        if self.locked:
            self._lock()
        try:
            while not self.stopRequest:
                reason = self._notReadyReason()
                if reason:
                    self._pause(reason)
                    if self.connectionLost:
                        break
                    continue

                t_start = self.rtde_c.initPeriod()
                try:
                    self._handleCommand()
                    if self.locked:
                        self.feedback.send(FeedbackMessage.ROBOTLOCKED)
                    self.runState.run()
                except RuntimeError:
                    # ur_rtde raises when the robot stops taking commands in the middle of a
                    # cycle, e.g. a protective stop right after the check. Pause for that;
                    # anything else is a real error.
                    time.sleep(0.05)  # the receive data needs a moment to show the new state
                    if self._notReadyReason() is None:
                        raise
                    continue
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

    # --- robot not ready: protective stop, power off, connection lost ... -------------

    def _notReadyReason(self):
        """Why the robot can't be controlled right now, or None if it can.
        Reads only data the receive interface already has: no round trip to the controller."""
        try:
            if not (self.rtde_r.isConnected() and self.rtde_c.isConnected()):
                return "connection lost"
            safety = self.rtde_r.getSafetyMode()
            if safety not in SAFETY_OK:
                return SAFETY_MODES.get(safety, f"safety mode {safety}")
            if self.rtde_r.getRobotMode() != ROBOT_RUNNING:
                return "robot not running"
            if not self.rtde_c.isProgramRunning():
                return "control script not running"
        except RuntimeError:
            return "connection lost"
        return None

    @staticmethod
    def _hint(reason: str) -> str:
        if reason == "robot not running":
            return "Power the robot on and release the brakes on the teach pendant."
        if reason == "control script not running":
            return "Restarting the control script."
        return "Check the robot and its surroundings, then clear it on the teach pendant."

    def _pause(self, reason: str) -> None:
        """Waits until the robot can be controlled again, then continues in stop mode and
        locked: the robot only moves again after a /stop. Never clears a stop by itself."""
        # the control script stops a moment before the robot reports why (e.g. power off):
        # let the state settle, so the first message names the real reason
        time.sleep(0.3)
        reason = self._notReadyReason() or reason
        if reason == "connection lost":
            # ur_rtde can't repair a lost control connection in the same process (its
            # reconnect never finishes or crashes), so this process ends: start.command
            # (robot.py) starts robot control again as soon as the robot answers.
            self.connectionLost = True
            self.feedback.send(FeedbackMessage.ROBOTNOTREADY, [reason])
            logging.error("Connection to the robot lost. Check the robot and the network cable. "
                          "Robot control ends now (start.command starts it again when the robot is back).")
            return
        logging.warning("Robot can't be controlled: %s. %s Robot control continues by itself "
                        "(locked, until you send /stop) when the robot is ready.", reason, self._hint(reason))
        self._forgetCommand()
        self.feedback.resetThrottle(FeedbackMessage.ROBOTNOTREADY)
        lastTry = 0.0
        while not self.stopRequest:
            self.feedback.send(FeedbackMessage.ROBOTNOTREADY, [reason])
            now = time.monotonic()
            if now - lastTry >= RETRY_SECONDS:
                lastTry = now
                self._tryToRecover(reason)
            time.sleep(0.1)

            newReason = self._notReadyReason()
            if newReason is None:
                break
            if newReason == "connection lost":
                self.connectionLost = True
                logging.error("Connection to the robot lost. Robot control ends now "
                              "(start.command starts it again when the robot is back).")
                return
            if newReason != reason:
                reason = newReason
                logging.warning("Robot can't be controlled: %s. %s", reason, self._hint(reason))
                self.feedback.resetThrottle(FeedbackMessage.ROBOTNOTREADY)
        if self.stopRequest:
            return

        self.runState.enter()  # stop state: report /stopped as soon as the robot is steady
        self.feedback.send(FeedbackMessage.ROBOTREADY)
        self._lock()

    def _lock(self) -> None:
        """Ignores all commands until a /stop arrives. A patch may send poses all the time:
        without the lock the robot would start to move the moment somebody clears a stop on
        the teach pendant, while they still stand next to it."""
        self.mailbox.discardAll()  # a /stop from before the robot was ready doesn't count
        self.locked = True
        self.feedback.resetThrottle(FeedbackMessage.ROBOTLOCKED)
        logging.warning("Robot ready, but locked: send /stop (the stop button in your patch) "
                        "to continue. Until then all commands are ignored.")

    def _forgetCommand(self) -> None:
        """Back to stop mode without commands to the robot (it doesn't take any right now)."""
        self.mailbox.clear()
        if self.runState is self.stopState:
            return
        self.previousRunState = self.runState
        try:
            self.runState.leave()
        except RuntimeError:
            pass  # e.g. stopJ or endTeachMode: the robot has stopped anyway
        self.runState = self.stopState

    def _tryToRecover(self, reason: str) -> None:
        try:
            if reason == "control script not running":
                self.rtde_c.reuploadScript()
        except RuntimeError as error:
            logging.debug("Not recovered yet: %s", error)

    def _shutdown(self) -> None:
        if self.connectionLost:
            return  # no calls on a broken connection: they can hang. The process ends right away.
        try:
            if self.runState is not self.stopState and self._notReadyReason() is None:
                self.changeState(self.stopState)
            if self.rtde_c.isConnected():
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
