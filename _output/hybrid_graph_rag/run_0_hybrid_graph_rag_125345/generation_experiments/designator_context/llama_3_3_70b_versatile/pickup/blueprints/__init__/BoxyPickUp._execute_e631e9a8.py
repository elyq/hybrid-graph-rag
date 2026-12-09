# Node: BoxyPickUp._execute
# ID: BoxyPickUp._execute_e631e9a8
# Score: 0.7050341530078983
# Source: framework

    def _execute(self, desig):
        solution = desig.reference()
        if solution['cmd'] == 'pick':
            object = solution['object']
            robot = BulletWorld.robot
            grasp = robot_description.grasps.get_orientation_for_grasp(solution['grasp'])
            target = [object.get_position(), grasp]
            target = helper._transform_to_torso(target, robot)
            arm = "left" if solution['gripper'] == robot_description.get_tool_frame("left") else "right"
            joints = robot_description._safely_access_chains(arm).joints
            #tip = "r_wrist_roll_link" if solution['gripper'] == "r_gripper_tool_frame" else "l_wrist_roll_link"
            inv = request_ik(robot_description.base_frame, solution['gripper'], target, robot, joints)
            helper._apply_ik(robot, inv, solution['gripper'])
            #inv = p.calculateInverseKinematics(robot.id, robot.get_link_id(solution['gripper']), target,
            #                                   maxNumIterations=100)
            robot.attach(object, solution['gripper'])
            time.sleep(0.5)