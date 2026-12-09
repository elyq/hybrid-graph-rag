# Node: quaternion_rotate
# ID: quaternion_rotate_5ec84c0f
# Score: 0.8364427527407459
# Source: framework

def quaternion_rotate(q: List, v: List) -> List:
    q_conj = (-q[0], -q[1], -q[2], q[3])  # Conjugate of the quaternion
    v_quat = (*v, 0)  # Represent the vector as a quaternion with w=0
    return multiply_quaternions(multiply_quaternions(q, v_quat), q_conj)[:3]