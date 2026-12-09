class NavigateAction(ActionDesignatorDescription):
    """
    Lets the robot navigate to a position.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target: Pose
        """
        Position to which the robot should navigate
        """

        @with_tree
        def perform(self) -> None:
            NavigateMotion(target=self.target).resolve().perform()

        def to_sql(self) -> Base:
            raise NotImplementedError()

        def insert(
            self, session: sqlalchemy.orm.session.Session, *args, **kwargs
        ) -> Base:
            raise NotImplementedError()

    def __init__(self, targets: List[Pose], resolver=None):
        """
        Moves the robot to a target location.

        :param targets: A list of possible target locations
        :param resolver: An alternative resolver that returns a performable designator for a designator description
        """
        super(NavigateAction, self).__init__(resolver)
        self.targets: List[Pose] = targets

    def ground(self) -> Action:
        """
        Default resolver that returns a performable designator with the first entry in the list of possible targets

        :return: A performable designator
        """
        return self.Action(self.targets[0])

    def __iter__(self):
        """
        Iterates over all possible values for this designator and returns a performable action designator with the value.

        :return: A performable action designator
        """
        for target in self.targets:
            yield self.Action(target)