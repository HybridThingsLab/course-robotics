from FeedbackMessage import FeedbackMessage
from states.RobotState import RobotState


class StopState(RobotState):
    STEADY_SPEED = 0.0005  # rad/s: below this on every joint, the robot counts as steady

    def enter(self):
        if self.driveRobot:
            self.rtde_c.servoStop(2.0)
        # report /stopped as soon as the robot is steady, then every 10 seconds
        self.feedback.resetThrottle(FeedbackMessage.STOPPED)

    def run(self):
        # joint speeds come from the receive interface (no round trip to the controller,
        # unlike rtde_c.isSteady())
        if max(abs(v) for v in self.rtde_r.getActualQd()) < self.STEADY_SPEED:
            self.feedback.send(FeedbackMessage.STOPPED)
