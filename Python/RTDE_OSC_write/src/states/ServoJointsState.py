import time

from FeedbackMessage import FeedbackMessage
from states.RobotState import RobotState


class ServoJointsState(RobotState):
    """Follows a stream of joint positions. Each new set is checked once against the
    joint safety limits; in every control cycle the last valid target is servoed to."""

    def __init__(self, *args, dt: float) -> None:
        super().__init__(*args)
        self.velocity = 0.5
        self.acceleration = 0.5
        self.dt = dt
        self.lookahead_time = 0.2
        self.gain = 100

        self.newQ = None
        self.targetQ = None
        self.lastServo = 0.0

    def setJoints(self, jointData):
        self.newQ = list(jointData)

    def enter(self):
        self.newQ = None
        self.targetQ = None
        self.lastServo = 0.0

    def run(self) -> None:
        if self.newQ is not None:
            # A query to the controller (safety check, IK) sent right after servoJ, before
            # the controller has picked it up, cancels the servo motion. So wait two cycles.
            if time.monotonic() - self.lastServo < 2 * self.dt:
                return
            q, self.newQ = self.newQ, None
            if self.rtde_c.isJointsWithinSafetyLimits(q):
                self.targetQ = q
            else:
                self.feedback.send(FeedbackMessage.JOINTSAFETYVIOLATION)
                self.targetQ = None  # the robot holds where it is

        if self.targetQ is not None and self.driveRobot:
            self.rtde_c.servoJ(self.targetQ, self.velocity, self.acceleration,
                               self.dt, self.lookahead_time, self.gain)
            self.lastServo = time.monotonic()
