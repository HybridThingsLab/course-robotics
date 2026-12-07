import logging
import math
import time

from FeedbackMessage import FeedbackMessage
from states.RobotState import RobotState


class MoveJointsState(RobotState):
    """Large joint moves with moveJ. The move runs asynchronously, so the loop keeps
    running and /stop can interrupt it. New targets are ignored while a move runs."""

    # The controller reports an async move as running only shortly after it was started
    START_GRACE = 0.2  # seconds
    TCP_OFFSET = [0, 0, 0.175, 0, 0, 0]

    def __init__(self, *args, maxJointSpeed: float) -> None:
        super().__init__(*args)
        self.maxJointSpeed = maxJointSpeed
        self.distanceThreshold = 0.01
        self.pending = None      # (jointdata, speed, acceleration) waiting to start
        self.moving = False
        self.moveStarted = 0.0

    def setJoints(self, jointdata, speed, acceleration):
        if self.moving:
            logging.info("movejoints ignored: a move is still running")
            return
        self.pending = (list(jointdata), speed, acceleration)

    def enter(self):
        self.pending = None
        self.moving = False

    def run(self) -> None:
        if self.moving:
            running = self.rtde_c.getAsyncOperationProgress() >= 0
            if not running and time.monotonic() - self.moveStarted > self.START_GRACE:
                self.moving = False
                self.feedback.send(FeedbackMessage.MOVEJOINTSFINISHED)
                logging.debug("Arrived at pose %s", self.rtde_r.getActualTCPPose())
            return

        if self.pending is None:
            return
        jointdata, speed, acceleration = self.pending
        self.pending = None

        distance = math.dist(jointdata, self.rtde_r.getActualQ())
        if distance < self.distanceThreshold:
            logging.debug("movejoints skipped: already at target (distance %s)", distance)
            return

        if not self.rtde_c.isJointsWithinSafetyLimits(jointdata):
            self.feedback.send(FeedbackMessage.JOINTSAFETYVIOLATION)
            return
        targetpose = self.rtde_c.getForwardKinematics(jointdata, self.TCP_OFFSET)
        if not self.rtde_c.isPoseWithinSafetyLimits(targetpose):
            self.feedback.send(FeedbackMessage.POSESAFETYVIOLATION)
            return

        if speed > self.maxJointSpeed:
            logging.info("movejoints speed %g rad/s limited to %g rad/s (max_joint_speed in config.json)",
                         speed, self.maxJointSpeed)
            speed = self.maxJointSpeed

        if not self.driveRobot:
            logging.info("Dry run: would move to %s (speed %s, acceleration %s)", jointdata, speed, acceleration)
            return

        logging.debug("Moving to %s, speed %s, acceleration %s", jointdata, speed, acceleration)
        self.rtde_c.moveJ(jointdata, speed, acceleration, True)  # asynchronous
        self.moving = True
        self.moveStarted = time.monotonic()
        self.feedback.send(FeedbackMessage.MOVEJOINTSSTART)

    def leave(self):
        if self.moving and self.driveRobot:
            self.rtde_c.stopJ(2.0)
        self.moving = False
        self.pending = None
