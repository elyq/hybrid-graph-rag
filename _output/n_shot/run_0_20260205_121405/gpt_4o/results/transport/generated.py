#! pylint: skip-file
# type: ignore


class TransportAction(ActionDesignatorDescription):
    """
    Designator to let the robot transport an object from one location to another.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        """
        Action class for the Transport action.
        """

        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be transported.
        """

        arm: str
        """
        The arm that should be used for transporting.
        """

        start_location: Pose
        """
        The starting location of the object.
        """

        end_location: Pose
        """
        The target location where the object should be transported.
        """

        @with_tree
        def perform(self) -> None:
            """
            Perform the transport action using the specified object, arm, start location, and end location.
            """
            # Move to the start location
            MoveTCPMotion(self.start_location, self.arm).resolve().perform()
            # Pick up the object
            MoveGripperMotion(motion="close", gripper=self.arm).resolve().perform()
            # Move to the end location
            MoveTCPMotion(self.end_location, self.arm).resolve().perform()
            # Place the object
            MoveGripperMotion(motion="open", gripper=self.arm).resolve().perform()

        def to_sql(self) -> ORMTransportAction:
            """
            Convert the action to a corresponding SQL representation for storage.
            """
            return ORMTransportAction(self.arm)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            """
            Insert the transport action into the database session.
            """
            action = super().insert(session)
            # Additional logic for inserting transport action data goes here
            session.add(action)
            session.commit()

            return action

    def __init__(
        self,
        object_designator_description: ObjectDesignatorDescription,
        arms: List[str],
        start_locations: List[Pose],
        end_locations: List[Pose],
        resolver=None,
    ):
        """
        Initialize the TransportAction with object designators, arms, start locations, and end locations.

        :param object_designator_description: Object designator for the object to be transported.
        :param arms: List of possible arms that could be used.
        :param start_locations: List of possible start locations for the transport action.
        :param end_locations: List of possible end locations for the transport action.
        :param resolver: An optional resolver for dynamic parameter selection.
        """
        super(TransportAction, self).__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = (
            object_designator_description
        )
        self.arms: List[str] = arms
        self.start_locations: List[Pose] = start_locations
        self.end_locations: List[Pose] = end_locations

    def ground(self) -> Action:
        """
        Default resolver, returns a performable designator with the first entries from the lists of possible parameter.

        :return: A performable designator
        """
        return self.Action(
            self.object_designator_description.resolve(),
            self.arms[0],
            self.start_locations[0],
            self.end_locations[0],
        )