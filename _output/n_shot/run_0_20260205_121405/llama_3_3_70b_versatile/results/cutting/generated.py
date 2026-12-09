class CuttingAction(ActionDesignatorDescription):
    """
    Designator to let the robot perform a cutting action.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be cut.
        """
        arm: str
        """
        Arm that should be used for cutting.
        """
        tool_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the cutting tool.
        """

        @with_tree
        def perform(self) -> None:
            # Store the object's data copy at execution
            object_at_execution = self.object_designator.data_copy()
            robot = BulletWorld.robot
            # Retrieve object and robot from designators
            object = self.object_designator.bullet_world_object
            tool = self.tool_designator.bullet_world_object
            # Get grasp orientation and target pose
            grasp = robot_description.grasps.get_orientation_for_grasp("front")
            # oTm = Object Pose in Frame map
            oTm = object.get_pose()
            # Transform the object pose to the object frame, basically the origin of the object frame
            mTo = object.local_transformer.transform_to_object_frame(oTm, object)
            # Adjust the pose according to the special knowledge of the object designator
            adjusted_pose = self.object_designator.special_knowledge_adjustment_pose("front", mTo)
            # Transform the adjusted pose to the map frame
            adjusted_oTm = object.local_transformer.transform_pose(adjusted_pose, "map")
            # multiplying the orientation therefore "rotating" it, to get the correct orientation of the gripper
            ori = multiply_quaternions(
                [
                    adjusted_oTm.orientation.x,
                    adjusted_oTm.orientation.y,
                    adjusted_oTm.orientation.z,
                    adjusted_oTm.orientation.w,
                ],
                grasp,
            )

            # Set the orientation of the object pose by grasp in MAP
            adjusted_oTm.orientation.x = ori[0]
            adjusted_oTm.orientation.y = ori[1]
            adjusted_oTm.orientation.z = ori[2]
            adjusted_oTm.orientation.w = ori[3]

            # prepose depending on the gripper (its annoying we have to put pr2_1 here tbh
            # gripper_frame = "pr2_1/l_gripper_tool_frame" if self.arm == "left" else "pr2_1/r_gripper_tool_frame"
            gripper_frame = robot.get_link_tf_frame(
                robot_description.get_tool_frame(self.arm)
            )
            # First rotate the gripper, so the further calculations makes sense
            tmp_for_rotate_pose = object.local_transformer.transform_pose(
                adjusted_oTm, gripper_frame
            )
            tmp_for_rotate_pose.pose.position.x = 0
            tmp_for_rotate_pose.pose.position.y = 0
            tmp_for_rotate_pose.pose.position.z = -0.1
            gripper_rotate_pose = object.local_transformer.transform_pose(
                tmp_for_rotate_pose, "map"
            )

            # Perform Gripper Rotate
            # BulletWorld.current_bullet_world.add_vis_axis(gripper_rotate_pose)
            # MoveTCPMotion(gripper_rotate_pose, self.arm).resolve().perform()

            oTg = object.local_transformer.transform_pose(adjusted_oTm, gripper_frame)
            oTg.pose.position.x -= 0.1  # in x since this is how the gripper is oriented
            prepose = object.local_transformer.transform_pose(oTg, "map")

            # Perform the motion with the prepose and open gripper
            BulletWorld.current_bullet_world.add_vis_axis(prepose)
            MoveTCPMotion(prepose, self.arm).resolve().perform()
            MoveGripperMotion(motion="open", gripper=self.arm).resolve().perform()

            # Perform the motion with the adjusted pose -> actual grasp and close gripper
            BulletWorld.current_bullet_world.add_vis_axis(adjusted_oTm)
            MoveTCPMotion(adjusted_oTm, self.arm).resolve().perform()
            adjusted_oTm.pose.position.z += 0.03
            MoveGripperMotion(motion="close", gripper=self.arm).resolve().perform()
            tool_frame = robot_description.get_tool_frame(self.arm)
            robot.attach(tool, tool_frame)

            # Cutting motion
            cutting_pose = adjusted_oTm.copy()
            cutting_pose.pose.position.x += 0.1
            MoveTCPMotion(cutting_pose, self.arm).resolve().perform()

            # Release the object
            MoveGripperMotion(motion="open", gripper=self.arm).resolve().perform()

            # Remove the vis axis from the world
            BulletWorld.current_bullet_world.remove_vis_axis()

        def to_sql(self) -> ORMCuttingAction:
            return ORMCuttingAction(self.arm)

        def insert(
            self, session: sqlalchemy.orm.session.Session, **kwargs
        ) -> ORMCuttingAction:
            action = super().insert(session)

            if self.object_designator:
                od = self.object_designator.insert(
                    session,
                )
                action.object = od.id
            else:
                action.object = None

            if self.tool_designator:
                td = self.tool_designator.insert(
                    session,
                )
                action.tool = td.id
            else:
                action.tool = None

            session.add(action)
            session.commit()

            return action

    def __init__(
        self,
        object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ],
        tool_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ],
        arms: List[str],
        resolver=None,
    ):
        """
        Lets the robot perform a cutting action. The description needs an object designator describing the object that should be cut,
        a tool designator describing the cutting tool, and an arm that should be used as well as the grasp from which side the object should be cut.

        :param object_designator_description: List of possible object designator
        :param tool_designator_description: List of possible tool designator
        :param arms: List of possible arms that could be used
        :param resolver: An optional resolver that returns a performable designator with elements from the lists of possible paramter
        """
        super().__init__(resolver)
        self.object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ] = object_designator_description
        self.tool_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ] = tool_designator_description
        self.arms: List[str] = arms

    def ground(self) -> Action:
        """
        Default resolver, returns a performable designator with the first entries from the lists of possible parameter.

        :return: A performable designator
        """
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )
        tool_desig = (
            self.tool_designator_description
            if isinstance(
                self.tool_designator_description, ObjectDesignatorDescription.Object
            )
            else self.tool_designator_description.resolve()
        )
        return self.Action(obj_desig, self.arms[0], tool_desig)