# Node: BoxyAccessing._execute
# ID: BoxyAccessing._execute_e631e9a8
# Score: 0.7949731619320801
# Source: framework

    def _execute(self, desig):
        solution = desig.reference()
        if solution['cmd'] == 'access':
            kitchen = solution['part_of']
            robot = BulletWorld.robot
            gripper = solution['gripper']
            drawer_handle = solution['drawer_handle']
            drawer_joint = solution['drawer_joint']
            dis = solution['distance']
            robot.set_joint_state(robot_description.torso_joint, -0.1)
            arm = "left" if solution['gripper'] == robot_description.get_tool_frame("left") else "right"
            joints = robot_description._safely_access_chains(arm).joints
            #inv = p.calculateInverseKinematics(robot.id, robot.get_link_id(gripper), kitchen.get_link_position(drawer_handle))
            target = helper._transform_to_torso(kitchen.get_link_position_and_orientation(drawer_handle), robot)
            #target = (target[0], [0, 0, 0, 1])
            inv = request_ik(robot_description.base_frame, gripper, target , robot, joints )
            helper._apply_ik(robot, inv, gripper)
            time.sleep(0.2)
            cur_pose = robot.get_pose()
            robot.set_position([cur_pose[0]-dis, cur_pose[1], cur_pose[2]])
            han_pose = kitchen.get_link_position(drawer_handle)
            new_p = [[han_pose[0] - dis, han_pose[1], han_pose[2]], kitchen.get_link_orientation(drawer_handle)]
            new_p = helper._transform_to_torso(new_p, robot)
            inv = request_ik(robot_description.base_frame, gripper, new_p, robot, joints)
            helper._apply_ik(robot, inv, gripper)
            kitchen.set_joint_state(drawer_joint, 0.3)
            time.sleep(0.5)