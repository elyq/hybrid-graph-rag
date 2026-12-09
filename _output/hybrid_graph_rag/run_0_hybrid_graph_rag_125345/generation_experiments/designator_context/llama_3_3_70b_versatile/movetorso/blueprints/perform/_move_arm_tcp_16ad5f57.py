# Node: _move_arm_tcp
# ID: _move_arm_tcp_16ad5f57
# Score: 0.7865955194852883
# Source: framework

def _move_arm_tcp(target: Pose, robot: Object, arm: str) -> None:
    gripper = robot_description.get_tool_frame(arm)

    joints = robot_description.chains[arm].joints

    inv = request_ik(target, robot, joints, gripper)
    _apply_ik(robot, inv, joints)