# pylint: skip-file
# type: ignore

# Generated: TransportAction
# Exemplar: PickUpAction
# Valid: True

class TransportAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be transported
        """
        target_location: ObjectDesignatorDescription.Location
        """
        Location designator describing the target location to transport the object to
        """
        arm: str
        """
        The arm that should be used for transporting the object
        """
        transport_mode: str = "carry"
        """
        The mode of transport to be used. For example, 'carry', 'push', etc.
        """
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = dataclasses.field(init=False, default=None)
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """
        target_location_at_execution: Optional[ObjectDesignatorDescription.Location] = dataclasses.field(init=False, default=None)
        """
        The target location at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """

        @with_tree
        def perform(self) -> None:
            # Store the object's data copy at execution
            self.object_at_execution = self.object_designator.data_copy()
            self.target_location_at_execution = self.target_location.data_copy()
            robot = BulletWorld.robot
            # Retrieve object and robot from designators
            object = self.object_designator.bullet_world_object
            # Get grasp orientation and target pose
            grasp = robot_description.grasps.get_orientation_for_grasp(self.arm)
            # oTm = Object Pose in Frame map
            oTm = object.get_pose()
            # Transform the object pose to the object frame, basically the origin of the object frame
            mTo = object.local_transformer.transform_to_object_frame(oTm, object)
            # Adjust the pose according to the special knowledge of the object designator
            adjusted_pose = self.object_designator.special_knowledge_adjustment_pose(
                self.arm, mTo
            )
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

            # prepose depending on the gripper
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

            # Move to prepose at source
            BulletWorld.current_bullet_world.add_vis_axis(prepose)
            MoveTCPMotion(prepose, self.arm).resolve().perform()
            MoveGripperMotion(motion="open", gripper=self.arm).resolve().perform()

            # Move to grasp pose and close gripper
            BulletWorld.current_bullet_world.add_vis_axis(adjusted_oTm)
            MoveTCPMotion(adjusted_oTm, self.arm).resolve().perform()
            adjusted_oTm.pose.position.z += 0.03
            MoveGripperMotion(motion="close", gripper=self.arm).resolve().perform()
            tool_frame = robot_description.get_tool_frame(self.arm)
            robot.attach(object, tool_frame)

            # Lift object
            BulletWorld.current_bullet_world.add_vis_axis(adjusted_oTm)
            MoveTCPMotion(adjusted_oTm, self.arm).resolve().perform()

            # Move to destination prepose
            destination_pose = self.target_location.resolve()
            destination_prepose = object.local_transformer.transform_pose(destination_pose, gripper_frame)
            destination_prepose.pose.position.x -= 0.1
            destination_prepose_map = object.local_transformer.transform_pose(destination_prepose, "map")
            BulletWorld.current_bullet_world.add_vis_axis(destination_prepose_map)
            MoveTCPMotion(destination_prepose_map, self.arm).resolve().perform()

            # Move to destination pose and open gripper
            BulletWorld.current_bullet_world.add_vis_axis(destination_pose)
            MoveTCPMotion(destination_pose, self.arm).resolve().perform()
            MoveGripperMotion(motion="open", gripper=self.arm).resolve().perform()
            robot.detach(object)

            # Retract arm after placement
            retract_pose = object.local_transformer.transform_pose(destination_pose, gripper_frame)
            retract_pose.pose.position.x -= 0.1
            retract_pose_map = object.local_transformer.transform_pose(retract_pose, "map")
            BulletWorld.current_bullet_world.add_vis_axis(retract_pose_map)
            MoveTCPMotion(retract_pose_map, self.arm).resolve().perform()

            # Remove the vis axis from the world
            BulletWorld.current_bullet_world.remove_vis_axis()

        def to_sql(self) -> ORMTransportAction:
            return ORMTransportAction(self.arm, self.target_location)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            # try to create the object designator
            if self.object_at_execution:
                od = self.object_at_execution.insert(
                    session,
                )
                action.object = od.id
            else:
                action.object = None

            # try to create the target location designator
            if self.target_location_at_execution:
                loc = self.target_location_at_execution.insert(
                    session,
                )
                action.target_location = loc.id
            else:
                action.target_location = None

            session.add(action)
            session.commit()

            return action

    def __init__(
        self,
        object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ],
        target_location: Union[
            LocationDesignatorDescription, LocationDesignatorDescription.Location
        ],
        arms: List[str],
        grasps: List[str],
        resolver=None,
    ):
        super().__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = object_designator_description
        self.target_location: LocationDesignatorDescription = target_location
        self.arms: List[str] = arms
        self.grasps: List[str] = grasps

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )
        target_desig = (
            self.target_location
            if isinstance(
                self.target_location, ObjectDesignatorDescription.Location
            )
            else self.target_location.resolve()
        )

        return self.Action(obj_desig, target_desig, self.arms[0], self.grasps[0])