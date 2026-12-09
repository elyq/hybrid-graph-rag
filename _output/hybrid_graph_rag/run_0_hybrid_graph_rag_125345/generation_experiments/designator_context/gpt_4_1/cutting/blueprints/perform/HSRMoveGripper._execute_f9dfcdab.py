# Node: HSRMoveGripper._execute
# ID: HSRMoveGripper._execute_f9dfcdab
# Score: 0.7777274914876606
# Source: framework

    def _execute(self, desig):
        solution = desig.reference()
        if solution['cmd'] == "move-gripper":
            robot = BulletWorld.robot
            gripper = solution['gripper']
            motion = solution['motion']
            for joint, state in robot_description.get_static_gripper_chain(gripper, motion).items():
                robot.set_joint_state(joint, state)
            time.sleep(0.5)