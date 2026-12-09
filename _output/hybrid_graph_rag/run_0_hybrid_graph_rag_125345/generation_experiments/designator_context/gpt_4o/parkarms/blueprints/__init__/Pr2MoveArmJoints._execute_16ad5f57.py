# Node: Pr2MoveArmJoints._execute
# ID: Pr2MoveArmJoints._execute_16ad5f57
# Score: 0.7147470873030335
# Source: framework

    def _execute(self, desig: MoveArmJointsMotion.Motion):

        robot = BulletWorld.robot
        if desig.right_arm_poses:
            robot.set_joint_states(desig.right_arm_poses)
        if desig.left_arm_poses:
            robot.set_joint_states(desig.left_arm_poses)