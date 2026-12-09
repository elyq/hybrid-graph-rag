# Node: ActionDesignatorDescription.Action.__post_init__
# ID: ActionDesignatorDescription.Action.__post_init___d4f3c57e
# Score: 0.8137949917206186
# Source: framework

        def __post_init__(self):
            self.robot_position = BulletWorld.robot.get_pose()
            self.robot_torso_height = BulletWorld.robot.get_joint_state(
                robot_description.torso_joint
            )
            self.robot_type = BulletWorld.robot.type