import rtde_control
import rtde_receive

from OSCFeedback import OSCFeedback
from states.RobotStateType import RobotStateType


class RobotState:
    def __init__(self, statetype: RobotStateType, rtde_r: rtde_receive.RTDEReceiveInterface,
                 rtde_c: rtde_control.RTDEControlInterface, driveRobot: bool, feedback: OSCFeedback) -> None:
        self.statetype = statetype
        self.rtde_r = rtde_r
        self.rtde_c = rtde_c
        self.driveRobot = driveRobot
        self.feedback = feedback

    def enter(self):
        """called once when the state is entered"""

    def run(self) -> None:
        """called once per control cycle; must not block"""

    def leave(self):
        """called once when the state is left"""

    def getStateType(self) -> RobotStateType:
        return self.statetype
