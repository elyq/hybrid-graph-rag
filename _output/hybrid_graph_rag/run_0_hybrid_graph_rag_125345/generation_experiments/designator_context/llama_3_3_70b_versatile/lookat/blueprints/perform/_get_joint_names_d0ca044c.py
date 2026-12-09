# Node: _get_joint_names
# ID: _get_joint_names_d0ca044c
# Score: 0.6917558391974361
# Source: framework

def _get_joint_names(robot: Object, tip_link: str) -> List[str]:
    res = []
    for i in range(p.getNumJoints(robot.id)):
        info = p.getJointInfo(robot.id, i)
        if info[2] != p.JOINT_FIXED:
            res.append(info[1])
    return res