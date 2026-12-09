#! pylint: skip-file
# type: ignore


class ParkArmsAction(ActionDesignatorDescription):
    """
    Parks the robot's arms in a predefined position.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        arms: str
        """
        Which arms to park, e.g., 'left', 'right', or 'both'
        """

        @with_tree
        def perform(self) -> None:
            ParkArmsMotion(self.arms).resolve().perform()

        def to_sql(self) -> Base:
            raise NotImplementedError()

        def insert(
            self, session: sqlalchemy.orm.session.Session, *args, **kwargs
        ) -> Base:
            raise NotImplementedError()

    def __init__(self, arms: List[str], resolver=None):
        """
        Parks the specified arms of the robot.

        :param arms: A list of possible arms to park ('left', 'right', 'both')
        :param resolver: An alternative resolver that returns a performable designator for the list of possible arms
        """
        super(ParkArmsAction, self).__init__(resolver)
        self.arms: List[str] = arms

    def ground(self) -> Action:
        """
        Default resolver that returns a performable designator with the first entry from the list of possible arms.

        :return: A performable designator
        """
        return self.Action(self.arms[0])