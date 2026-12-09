# Node: DonbotMoveHead._execute
# ID: DonbotMoveHead._execute_3218db3f
# Score: 0.7667750649706986
# Source: framework

    def _execute(self, desig):
        solutions = desig.reference()
        if solutions['cmd'] == 'looking':
            robot = BulletWorld.robot
            neck_base_frame = local_transformer.projection_namespace + '/' + robot_description.chains["neck"].base_link if \
                local_transformer.projection_namespace else \
                robot_description.chains["neck"].base_link
            if type(solutions['target']) is str:
                target = local_transformer.projection_namespace + '/' + solutions['target'] if \
                    local_transformer.projection_namespace else \
                    solutions['target']
                pose_in_neck_base = local_transformer.tf_transform(neck_base_frame, target)
            elif helper_deprecated.is_list_pose(solutions['target']) or helper_deprecated.is_list_position(solutions['target']):
                pose = helper_deprecated.ensure_pose(solutions['target'])
                pose_in_neck_base = local_transformer.tf_pose_transform(local_transformer.map_frame, neck_base_frame, pose)

            vector = pose_in_neck_base[0]
            # +x as forward
            # +y as left
            # +z as up
            x = vector[0]
            y = vector[1]
            z = vector[2]
            conf = None
            if y > 0:
                conf = "left"
            else:
                conf = "right"
            for joint, state in robot_description.get_static_joint_chain("neck", conf).items():
                robot.set_joint_state(joint, state)