class SetGripperAction(ActionDesignatorDescription):
    """
    Sets the gripper of the robot to a specified width.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        arm: str
        """
        Arm that should be used for setting the gripper
        """
        width: float
        """
        Width to which the gripper should be set
        """

        @with_tree
        def perform(self) -> None:
            MoveGripperMotion(motion="set", gripper=self.arm, width=self.width).resolve().perform()

        def to_sql(self) -> ORMSetGripperAction:
            return ORMSetGripperAction(self.arm, self.width)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs) -> ORMSetGripperAction:
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, arms: List[str], widths: List[float], resolver=None):
        """
        Sets the gripper of the robot to a specified width.

        :param arms: List of possible arms that could be used
        :param widths: List of possible widths to which the gripper could be set
        :param resolver: An optional resolver that returns a performable designator for the list of possible parameter
        """
        super(SetGripperAction, self).__init__(resolver)
        self.arms: List[str] = arms
        self.widths: List[float] = widths

    def ground(self) -> Action:
        """
        Default resolver that returns a performable designator with the first entries from the lists of possible parameter.

        :return: A performable designator
        """
        return self.Action(self.arms[0], self.widths[0])

    def __iter__(self):
        """
        Iterates over all possible values for this designator and returns a performable action designator with the value.

        :return: A performable action designator
        """
        for arm, width in itertools.product(self.arms, self.widths):
            yield self.Action(arm, width)