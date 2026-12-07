import math
import time

# UR5e Denavit-Hartenberg parameters (Universal Robots), in meters and radians
UR5E_D = (0.1625, 0.0, 0.0, 0.1333, 0.0997, 0.0996)
UR5E_A = (0.0, -0.425, -0.3922, 0.0, 0.0, 0.0)
UR5E_ALPHA = (math.pi / 2, 0.0, 0.0, math.pi / 2, -math.pi / 2, 0.0)


def toolPosition(q, tcpOffset=(0.0, 0.0, 0.0)):
    """Position X, Y, Z of the tool (TCP) of a UR5e for the joint positions q, seen from
    the base. Computed here, without asking the robot, so it costs no time in the loop."""
    # 4x4 transform as 3x3 rotation r and translation p
    r = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
    p = [0.0, 0.0, 0.0]
    for theta, d, a, alpha in zip(q, UR5E_D, UR5E_A, UR5E_ALPHA):
        ct, st = math.cos(theta), math.sin(theta)
        ca, sa = math.cos(alpha), math.sin(alpha)
        joint = ((ct, -st * ca, st * sa), (st, ct * ca, -ct * sa), (0.0, sa, ca))
        offset = (a * ct, a * st, d)
        p = [p[i] + sum(r[i][k] * offset[k] for k in range(3)) for i in range(3)]
        r = [[sum(r[i][k] * joint[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    return [p[i] + sum(r[i][k] * tcpOffset[k] for k in range(3)) for i in range(3)]


class SpeedLimiter:
    """Moves towards a target in small steps, so the robot never gets faster than
    maxToolSpeed (m/s, the tool) and maxJointSpeed (rad/s, every joint) - also when the
    target jumps, e.g. when the robot stands somewhere else than the patch expects.

    The step size comes from the real time since the last step, not from the planned
    cycle time: a cycle can take longer, e.g. while a new pose is checked by the robot."""

    MAX_ELAPSED = 0.1  # seconds: after a longer pause, step as if only this much time passed

    def __init__(self, maxToolSpeed: float, maxJointSpeed: float, tcpOffset=(0.0, 0.0, 0.0)) -> None:
        self.maxToolSpeed = maxToolSpeed
        self.maxJointSpeed = maxJointSpeed
        self.tcpOffset = tuple(tcpOffset[:3])
        self.q = None
        self._position = None
        self._lastStep = 0.0
        self.elapsed = 0.0  # time the last step stands for: give it to servoJ as its time

    def reset(self, q) -> None:
        """Start from these joint positions - always the robot's actual ones."""
        self.q = list(q)
        self._position = toolPosition(self.q, self.tcpOffset)
        self._lastStep = time.monotonic()

    def step(self, targetQ, now=None):
        """The joint positions for the next control cycle, one limited step towards targetQ."""
        now = time.monotonic() if now is None else now
        elapsed = min(now - self._lastStep, self.MAX_ELAPSED)
        self._lastStep = now
        self.elapsed = elapsed
        maxJointStep = self.maxJointSpeed * elapsed
        maxToolStep = self.maxToolSpeed * elapsed

        delta = [t - c for t, c in zip(targetQ, self.q)]
        largest = max(abs(d) for d in delta)
        if largest > maxJointStep:
            delta = [d * maxJointStep / largest for d in delta] if largest else delta

        candidate = [c + d for c, d in zip(self.q, delta)]
        position = toolPosition(candidate, self.tcpOffset)
        distance = math.dist(position, self._position)
        if distance > maxToolStep:
            # the steps are small (millimeters), so scaling them is accurate enough
            scale = maxToolStep / distance
            candidate = [c + d * scale for c, d in zip(self.q, delta)]
            position = toolPosition(candidate, self.tcpOffset)

        self.q = candidate
        self._position = position
        return candidate
