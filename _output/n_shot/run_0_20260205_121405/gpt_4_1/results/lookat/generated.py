#! pylint: skip-file
# type: ignore

class LookatAction(ActionDesignatorDescription):
    """
    Directs the robot's sensors (e.g., head or camera) to look at a specified target location.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target_location: Pose
        """
        The pose in the world the robot should look at.
        """

        @with_tree
        def perform(self) -> None:
            LookAtMotion(self.target_location).resolve().perform()

        def to_sql(self) -> Base:
            return ORMLookatAction()

        def insert(self, session, *args, **kwargs) -> Base:
            # initialize position and orientation
            position = Position(*self.target_location.position_as_list())
            orientation = Quaternion(*self.target_location.orientation_as_list())

            # add those to the database and get the primary keys
            session.add(position)
            session.add(orientation)
            session.commit()

            # create the lookat action orm object
            action = super().insert(session)

            # set foreign keys
            action.position = position.id
            action.orientation = orientation.id

            # add it to the db
            session.add(action)
            session.commit()

            return action

    def __init__(self, target_locations: List[Pose], resolver=None):
        """
        Directs the robot to look at a location.

        :param target_locations: A list of possible target locations for the lookat action.
        :param resolver: An alternative resolver that creates a performable designator from the list of possible parameter
        """
        super().__init__(resolver)
        self.target_locations: List[Pose] = target_locations

    def ground(self) -> Action:
        """
        Default resolver that returns a performable designator with the first entry of possible target locations.

        :return: A performable designator
        """
        return self.Action(self.target_locations[0])