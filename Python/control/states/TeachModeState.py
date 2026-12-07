from states.RobotState import RobotState


class TeachModeState(RobotState):
    """The arm can be moved by hand (freedrive)."""

    def enter(self):
        if self.driveRobot:
            self.rtde_c.teachMode()

    def leave(self):
        if self.driveRobot:
            self.rtde_c.endTeachMode()
