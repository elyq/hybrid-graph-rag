#! pylint: skip-file
# type: ignore

class SetgripperAction(ActionDesignatorDescription):
    """
    Sets the state of a gripper (open or close) on a specified arm.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        arm: str
        """
        The arm whose gripper should be set (e.g., 'left' or 'right').
        """
        state: str
        """
        The desired state of the gripper ('open' or 'close').
        """

        @with_tree
        def perform(self) -> None:
            MoveGripperMotion(motion=self.state, gripper=self.arm).resolve().perform()

        def to_sql(self) -> Base:
            raise NotImplementedError()

        def insert(
            self, session: sqlalchemy.orm.session.Session, *args, **kwargs
        ) -> Base:
            raise NotImplementedError()

    def __init__(self, arms: List[str], states: List[str], resolver=None):
        """
        Sets the state of a gripper on a specified arm.

        :param arms: List of possible arms whose gripper can be set.
        :param states: List of possible gripper states ('open', 'close').
        :param resolver: An optional resolver that returns a performable designator for the list of possible parameters.
        """
        super(SetgripperAction, self).__init__(resolver)
        self.arms: List[str] = arms
        self.states: List[str] = states

    def ground(self) -> Action:
        """
        Default resolver that returns a performable designator with the first entries from the lists of possible parameters.

        :return: A performable designator
        """
        return self.Action(self.arms[0], self.states[0])