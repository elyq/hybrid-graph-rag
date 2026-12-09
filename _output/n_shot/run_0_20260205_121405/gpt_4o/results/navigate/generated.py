#! pylint: skip-file
# type: ignore

class NavigateAction(ActionDesignatorDescription):
    """
    Designator to let the robot navigate to a target location.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target_location: Pose
        """
        Target location to which the robot should navigate.
        """

        @with_tree
        def perform(self) -> None:
            """
            Perform the navigation action to the specified target location.
            """
            NavigateMotion(target=self.target_location).resolve().perform()

        def to_sql(self) -> Base:
            raise NotImplementedError()

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            raise NotImplementedError()

    def __init__(self, target_locations: List[Pose], resolver=None):
        """
        Initialize the NavigateAction with target locations.

        :param target_locations: List of possible target locations to navigate to.
        :param resolver: An optional resolver for dynamic parameter selection.
        """
        super(NavigateAction, self).__init__(resolver)
        self.target_locations: List[Pose] = target_locations

    def ground(self) -> Action:
        """
        Default resolver that returns a performable designator with the first entry from the list of possible target locations.

        :return: A performable designator
        """
        return self.Action(self.target_locations[0])