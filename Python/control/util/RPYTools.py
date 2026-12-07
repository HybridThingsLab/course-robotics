import math

from .MatMult import matrix_multiply


def RPYtoVec(roll, pitch, yaw):
    """Roll, pitch, yaw (radians, like URScript's rpy2rotvec) to a rotation vector rx, ry, rz."""
    yawMatrix = [
        [math.cos(yaw), -math.sin(yaw), 0],
        [math.sin(yaw), math.cos(yaw), 0],
        [0, 0, 1],
    ]
    pitchMatrix = [
        [math.cos(pitch), 0, math.sin(pitch)],
        [0, 1, 0],
        [-math.sin(pitch), 0, math.cos(pitch)],
    ]
    rollMatrix = [
        [1, 0, 0],
        [0, math.cos(roll), -math.sin(roll)],
        [0, math.sin(roll), math.cos(roll)],
    ]
    R = matrix_multiply(matrix_multiply(yawMatrix, pitchMatrix), rollMatrix)
    return matrixToVec(R)


def matrixToVec(R):
    """Rotation matrix to rotation vector (axis * angle), also for angles of 0 and 180 degrees."""
    cosTheta = ((R[0][0] + R[1][1] + R[2][2]) - 1) / 2
    theta = math.acos(max(-1.0, min(1.0, cosTheta)))  # clamp: rounding can leave [-1, 1]

    if theta < 1e-9:
        return 0.0, 0.0, 0.0

    if math.pi - theta > 1e-6:
        multi = theta / (2 * math.sin(theta))
        return (multi * (R[2][1] - R[1][2]),
                multi * (R[0][2] - R[2][0]),
                multi * (R[1][0] - R[0][1]))

    # about 180 degrees: sin(theta) is ~0, take the axis from the diagonal instead
    x = math.sqrt(max(0.0, (R[0][0] + 1) / 2))
    y = math.sqrt(max(0.0, (R[1][1] + 1) / 2))
    z = math.sqrt(max(0.0, (R[2][2] + 1) / 2))
    if x >= y and x >= z:
        y = math.copysign(y, R[0][1])
        z = math.copysign(z, R[0][2])
    elif y >= z:
        x = math.copysign(x, R[0][1])
        z = math.copysign(z, R[1][2])
    else:
        x = math.copysign(x, R[0][2])
        y = math.copysign(y, R[1][2])
    return x * theta, y * theta, z * theta
