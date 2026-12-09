#! pylint: skip-file
# type: ignore


class PlaceAction(ActionDesignatorDescription):
    """
    Designator to let the robot place an object at a target location.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):

        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be placed.
        """

        arm: str
        """
        The arm that should be used for placing the object.
        """

        target_location: Pose
        """
        The target location where the object should be placed.
        """

        object_at_execution: Optional[ObjectDesignatorDescription.Object] = (
            dataclasses.field(init=False)
        )
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """

        @with_tree
        def perform(self) -> None:
            # Store the object's data copy at execution
            self.object_at_execution = self.object_designator.data_copy()
            robot = BulletWorld.robot
            object = self.object_designator.bullet_world_object

            # Get the pose for placing
            place_pose = self.target_location

            # Get grasp orientation for the arm (assume 'front' grasp for placing)
            grasp = robot_description.grasps.get_orientation_for_grasp("front")

            # Transform the place pose to the object frame
            mTo = object.local_transformer.transform_to_object_frame(place_pose, object)
            adjusted_pose = self.object_designator.special_knowledge_adjustment_pose(
                "front", mTo
            )
            adjusted_place_pose = object.local_transformer.transform_pose(adjusted_pose, "map")

            # Multiply orientation for correct gripper orientation
            ori = multiply_quaternions(
                [
                    adjusted_place_pose.orientation.x,
                    adjusted_place_pose.orientation.y,
                    adjusted_place_pose.orientation.z,
                    adjusted_place_pose.orientation.w,
                ],
                grasp,
            )
            adjusted_place_pose.orientation.x = ori[0]
            adjusted_place_pose.orientation.y = ori[1]
            adjusted_place_pose.orientation.z = ori[2]
            adjusted_place_pose.orientation.w = ori[3]

            # Prepose: move above the place location
            gripper_frame = robot.get_link_tf_frame(
                robot_description.get_tool_frame(self.arm)
            )
            oTg = object.local_transformer.transform_pose(adjusted_place_pose, gripper_frame)
            oTg.pose.position.x -= 0.1  # Move back along x
            prepose = object.local_transformer.transform_pose(oTg, "map")

            # Move to prepose
            BulletWorld.current_bullet_world.add_vis_axis(prepose)
            MoveTCPMotion(prepose, self.arm).resolve().perform()

            # Move to place pose
            BulletWorld.current_bullet_world.add_vis_axis(adjusted_place_pose)
            MoveTCPMotion(adjusted_place_pose, self.arm).resolve().perform()

            # Open gripper to release object
            MoveGripperMotion(motion="open", gripper=self.arm).resolve().perform()
            tool_frame = robot_description.get_tool_frame(self.arm)
            robot.detach(object, tool_frame)

            # Move arm up after placing
            lift_pose = adjusted_place_pose.copy()
            lift_pose.pose.position.z += 0.03
            BulletWorld.current_bullet_world.add_vis_axis(lift_pose)
            MoveTCPMotion(lift_pose, self.arm).resolve().perform()

            # Remove the vis axis from the world
            BulletWorld.current_bullet_world.remove_vis_axis()

        def to_sql(self) -> ORMPlaceAction:
            return ORMPlaceAction(self.arm)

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

            # insert target location pose
            position = Position(*self.target_location.position_as_list())
            orientation = Quaternion(*self.target_location.orientation_as_list())
            session.add(position)
            session.add(orientation)
            session.commit()
            action.position = position.id
            action.orientation = orientation.id

            session.add(action)
            session.commit()

            return action

    def __init__(
        self,
        object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ],
        arms: List[str],
        target_locations: List[Pose],
        resolver=None,
    ):
        """
        Lets the robot place an object at a target location.

        :param object_designator_description: Object designator describing the object that should be placed
        :param arms: List of possible arms that could be used
        :param target_locations: List of possible target locations for placing the object
        :param resolver: An optional resolver that returns a performable designator with elements from the lists of possible parameter
        """
        super().__init__(resolver)
        self.object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ] = object_designator_description
        self.arms: List[str] = arms
        self.target_locations: List[Pose] = target_locations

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
        return self.Action(obj_desig, self.arms[0], self.target_locations[0])