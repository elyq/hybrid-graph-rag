# Node: multiply_quaternions
# ID: multiply_quaternions_5ec84c0f
# Score: 0.8728549480438232
# Source: framework

def multiply_quaternions(q1, q2) -> List:
    x1, y1, z1, w1 = q1
    x2, y2, z2, w2 = q2

    w = w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2
    x = w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2
    y = w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2
    z = w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2

    return (x, y, z, w)