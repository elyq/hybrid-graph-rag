class ParkArmsAction(ActionDesignatorDescription):
    """
    Parks the arms of the robot
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        arms: str
        """
        The arms that should be parked
        """

        @with_tree
        def perform(self) -> None:
            ParkArmsMotion(arms=self.arms).resolve().perform()

        def to_sql(self) -> ORMParkArmsAction:
            return ORMParkArmsAction(self.arms)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs) -> ORMParkArmsAction:
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, arms: List[str], resolver=None):
        """
        Parks the arms of the robot

        :param arms: A list of possible arms to park
        :param resolver: An alternative resolver that returns a performable designator for a designator description
        """
        super(ParkArmsAction, self).__init__(resolver)
        self.arms: List[str] = arms

    def ground(self) -> Action:
        """
        Default resolver that returns a performable designator with the first element in the arms list.

        :return: A performable designator
        """
        return self.Action(self.arms[0])

    class Arms(Enum):
        LEFT = "left"
        RIGHT = "right"
        BOTH = "both"