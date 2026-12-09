# Node: BoxyPlace._execute
# ID: BoxyPlace._execute_e631e9a8
# Score: 0.7177370142462616
# Source: framework

    def _execute(self, desig):
        solution = desig.reference()
        if solution['cmd'] == 'place':
            object = solution['object']
            robot = BulletWorld.robot
            target = object.get_position_and_orientation()
            target = helper._transform_to_torso(target, robot)
            arm = "left" if solution['gripper'] == robot_description.get_tool_frame("left") else "right"
            joints = robot_description._safely_access_chains(arm).joints
            #tip = "r_wrist_roll_link" if solution['gripper'] == "r_gripper_tool_frame" else "l_wrist_roll_link"
            inv = request_ik(robot_description.base_frame, solution['gripper'], target, robot, joints)
            helper._apply_ik(robot, inv, solution['gripper'])
            robot.detach(object)
            time.sleep(0.5)