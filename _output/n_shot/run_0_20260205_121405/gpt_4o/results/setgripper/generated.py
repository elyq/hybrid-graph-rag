class SetGripperAction(ActionDesignatorDescription):
    """
    Sets the gripper to a specified position.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        gripper: str
        """
        The gripper that should be set. For example, 'left' or 'right'.
        """

        position: float
        """
        The position to set the gripper to.
        """

        @with_tree
        def perform(self) -> None:
            """
            Perform the action to set the gripper to the specified position.
            """
            SetGripperMotion(gripper=self.gripper, position=self.position).resolve().perform()

        def to_sql(self) -> Base:
            raise NotImplementedError()

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            raise NotImplementedError()

    def __init__(self, grippers: List[str], positions: List[float], resolver=None):
        """
        Initialize the SetGripperAction with grippers and positions.

        :param grippers: List of possible grippers that could be used.
        :param positions: List of possible positions for the gripper.
        :param resolver: An optional resolver for dynamic parameter selection.
        """
        super(SetGripperAction, self).__init__(resolver)
        self.grippers: List[str] = grippers
        self.positions: List[float] = positions

    def ground(self) -> Action:
        """
        Default resolver, returns a performable designator with the first entries from the lists of possible parameters.

        :return: A performable designator
        """
        return self.Action(self.grippers[0], self.positions[0])