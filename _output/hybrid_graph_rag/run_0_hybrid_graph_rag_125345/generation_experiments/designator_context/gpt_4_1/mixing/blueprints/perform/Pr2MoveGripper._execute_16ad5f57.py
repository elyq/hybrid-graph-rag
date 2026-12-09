# Node: Pr2MoveGripper._execute
# ID: Pr2MoveGripper._execute_16ad5f57
# Score: 0.6949571040107099
# Source: framework

    def _execute(self, desig: MoveGripperMotion.Motion):
        robot = BulletWorld.robot
        gripper = desig.gripper
        motion = desig.motion
        for joint, state in robot_description.get_static_gripper_chain(gripper, motion).items():
            robot.set_joint_state(joint, state)