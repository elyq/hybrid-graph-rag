#! pylint: skip-file
# type: ignore


class NavigateAction(ActionDesignatorDescription):
    """
    Navigates the robot to a target pose.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target: Pose
        """
        Target pose to which the robot should navigate.
        """

        @with_tree
        def perform(self) -> None:
            NavigatingMotion(target=self.target).resolve().perform()

        def to_sql(self) -> Base:
            raise NotImplementedError()

        def insert(
            self, session: sqlalchemy.orm.session.Session, *args, **kwargs
        ) -> Base:
            raise NotImplementedError()

    def __init__(self, targets: List[Pose], resolver=None):
        """
        Initializes the NavigateAction with a list of possible target poses.

        :param targets: A list of possible target poses to navigate to.
        :param resolver: An optional resolver that returns a performable designator for a list of possible target poses.
        """
        super(NavigateAction, self).__init__(resolver)
        self.targets: List[Pose] = targets

    def ground(self) -> Action:
        """
        Default resolver that returns a performable designator with the first entry in the list of possible targets.

        :return: A performable designator
        """
        return self.Action(self.targets[0])