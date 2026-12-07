import time

from FeedbackMessage import FeedbackMessage
from states.RobotState import RobotState


class ServoJointsState(RobotState):
    """Follows a stream of joint positions. Each new set is checked once against the
    joint safety limits; in every control cycle the robot moves one speed-limited step
    towards the last valid target."""

    def __init__(self, *args, dt: float, limiter) -> None:
        super().__init__(*args)
        self.limiter = limiter
        self.velocity = 0.5
        self.acceleration = 0.5
        self.dt = dt
        self.lookahead_time = 0.2
        self.gain = 100

        self.newQ = None
        self.checkedQ = None
        self.targetQ = None
        self.lastServo = 0.0

    def setJoints(self, jointData):
        # patches send the same joints every frame while they stand still: check them only once
        # (invalid ones are checked again, so the feedback keeps coming)
        if list(jointData) != self.checkedQ or self.targetQ is None:
            self.newQ = list(jointData)

    def enter(self):
        self.newQ = None
        self.checkedQ = None
        self.targetQ = None
        self.lastServo = 0.0

    def run(self) -> None:
        if self.newQ is not None:
            # A query to the controller (safety check, IK) sent right after servoJ, before
            # the controller has picked it up, cancels the servo motion. So wait two cycles.
            if time.monotonic() - self.lastServo < 2 * self.dt:
                return
            q, self.newQ = self.newQ, None
            self.checkedQ = q
            holding = self.targetQ is None
            if self.rtde_c.isJointsWithinSafetyLimits(q):
                self.targetQ = q
                if holding:
                    # (re)start from where the robot really is, not from where the patch is
                    self.limiter.reset(self.rtde_r.getActualQ())
            else:
                self.feedback.send(FeedbackMessage.JOINTSAFETYVIOLATION)
                self.targetQ = None  # the robot holds where it is

        if self.targetQ is not None:
            q = self.limiter.step(self.targetQ)
            if self.driveRobot:
                # a step after a slow cycle is larger: let the robot take as long for it
                # as the step stands for, so it moves evenly instead of in jerks
                self.rtde_c.servoJ(q, self.velocity, self.acceleration,
                                   max(self.dt, self.limiter.elapsed), self.lookahead_time, self.gain)
                self.lastServo = time.monotonic()
