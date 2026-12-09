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

        @with_tree
        def perform(self) -> None:
            """
            Perform the place action using the specified object, arm, and target location.
            """
            # Retrieve object and robot from designators
            object = self.object_designator.bullet_world_object
            robot = BulletWorld.robot

            # Get the target pose for placing the object
            target_pose = self.target_location

            # Move to the target location
            BulletWorld.current_bullet_world.add_vis_axis(target_pose)
            MoveTCPMotion(target_pose, self.arm).resolve().perform()

            # Open the gripper to release the object
            MoveGripperMotion(motion="open", gripper=self.arm).resolve().perform()

            # Detach the object from the robot
            tool_frame = robot_description.get_tool_frame(self.arm)
            robot.detach(object, tool_frame)

            # Remove the visualization axis
            BulletWorld.current_bullet_world.remove_vis_axis()

        def to_sql(self) -> Base:
            raise NotImplementedError()

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            raise NotImplementedError()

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
        Initialize the PlaceAction with object designators, arms, and target locations.

        :param object_designator_description: Object designator for the object to be placed.
        :param arms: List of possible arms that could be used.
        :param target_locations: List of possible target locations for placing the object.
        :param resolver: An optional resolver for dynamic parameter selection.
        """
        super(PlaceAction, self).__init__(resolver)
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