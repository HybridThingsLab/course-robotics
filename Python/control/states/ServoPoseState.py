import logging
import time

from FeedbackMessage import FeedbackMessage
from states.RobotState import RobotState
from states.RotationModeType import RotationModeType
from util.RPYTools import RPYtoVec


class ServoPoseState(RobotState):
    """Follows a stream of TCP poses. Each new pose is checked once (safety limits,
    inverse kinematics); in every control cycle the robot moves one speed-limited step
    towards the last valid target."""

    def __init__(self, *args, dt: float, limiter) -> None:
        super().__init__(*args)
        self.limiter = limiter
        self.velocity = 0.5
        self.acceleration = 0.5
        self.dt = dt
        self.lookahead_time = 0.2
        self.gain = 100

        self.newPose = None      # pose received but not checked yet
        self.checkedPose = None  # the last pose that was checked
        self.targetQ = None      # joint positions of the last valid pose
        self.lastServo = 0.0  # when servoJ was last sent

    def setRobotPose(self, pose, rotationMode):
        pose = list(pose)
        if rotationMode == RotationModeType.RPY:
            pose[3:6] = RPYtoVec(pose[3], pose[4], pose[5])
        # patches send the same pose every frame while they stand still: check it only once
        # (an invalid one is checked again, so the feedback keeps coming)
        if pose != self.checkedPose or self.targetQ is None:
            self.newPose = pose

    def enter(self):
        self.newPose = None
        self.checkedPose = None
        self.targetQ = None
        self.lastServo = 0.0

    def _check(self, pose):
        """Returns the joint positions for the pose, or None if it can't be reached safely."""
        if not self.rtde_c.isPoseWithinSafetyLimits(pose):
            self.feedback.send(FeedbackMessage.POSESAFETYVIOLATION)
            return None
        if not self.rtde_c.getInverseKinematicsHasSolution(pose):
            self.feedback.send(FeedbackMessage.IKNOSOLUTION)
            return None
        q = self.rtde_c.getInverseKinematics(pose)
        if not self.rtde_c.isJointsWithinSafetyLimits(q):
            self.feedback.send(FeedbackMessage.JOINTSAFETYVIOLATION)
            return None
        return q

    def run(self):
        if self.newPose is not None:
            # A query to the controller (safety check, IK) sent right after servoJ, before
            # the controller has picked it up, cancels the servo motion. So wait two cycles.
            if time.monotonic() - self.lastServo < 2 * self.dt:
                return
            pose, self.newPose = self.newPose, None
            self.checkedPose = pose
            holding = self.targetQ is None
            # an invalid pose clears the target: the robot holds where it is
            self.targetQ = self._check(pose)
            if holding and self.targetQ is not None:
                # (re)start from where the robot really is, not from where the patch is
                self.limiter.reset(self.rtde_r.getActualQ())

        if self.targetQ is not None:
            q = self.limiter.step(self.targetQ)
            if self.driveRobot:
                # a step after a slow cycle is larger: let the robot take as long for it
                # as the step stands for, so it moves evenly instead of in jerks
                self.rtde_c.servoJ(q, self.velocity, self.acceleration,
                                   max(self.dt, self.limiter.elapsed), self.lookahead_time, self.gain)
                self.lastServo = time.monotonic()
