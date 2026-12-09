# Node: _park_arms
# ID: _park_arms_e631e9a8
# Score: 0.6898152194074241
# Source: framework

def _park_arms(arm):

    robot = BulletWorld.robot
    if arm == "right":
        for joint, pose in robot_description.get_static_joint_chain("right", "park").items():
            robot.set_joint_state(joint, pose)
    if arm == "left":
        for joint, pose in robot_description.get_static_joint_chain("left", "park").items():
            robot.set_joint_state(joint, pose)