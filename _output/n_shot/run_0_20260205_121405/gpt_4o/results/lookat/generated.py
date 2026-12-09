#! pylint: skip-file
# type: ignore

class LookatAction(ActionDesignatorDescription):
    """
    Directs the robot's gaze to a specified target location.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target_location: Pose
        """
        Location to which the robot should direct its gaze
        """

        @with_tree
        def perform(self) -> None:
            LookAtMotion(self.target_location).resolve().perform()

        def to_sql(self) -> Base:
            raise NotImplementedError()

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            raise NotImplementedError()

    def __init__(self, target_locations: List[Pose], resolver=None):
        """
        Initializes the LookatAction with a list of possible target locations.

        :param target_locations: A list of possible target locations for the gaze.
        :param resolver: An alternative resolver that creates a performable designator from the list of possible parameters.
        """
        super(LookatAction, self).__init__(resolver)
        self.target_locations: List[Pose] = target_locations

    def ground(self) -> Action:
        """
        Default resolver that returns a performable designator with the first entry of possible target locations.

        :return: A performable designator
        """
        return self.Action(self.target_locations[0])