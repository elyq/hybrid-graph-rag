#! pylint: skip-file
# type: ignore

class ParkArmsAction(ActionDesignatorDescription):
    """
    Parks the robot's arms in a resting position.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        arms: List[str]
        """
        List of arms that should be parked
        """

        @with_tree
        def perform(self) -> None:
            for arm in self.arms:
                ParkArmMotion(arm).resolve().perform()

        def to_sql(self) -> Base:
            raise NotImplementedError()

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            raise NotImplementedError()

    def __init__(self, arms: List[str], resolver=None):
        """
        Initializes the ParkArmsAction with a list of arms to park.

        :param arms: A list of arms that should be parked
        :param resolver: An optional resolver for dynamic parameter selection
        """
        super(ParkArmsAction, self).__init__(resolver)
        self.arms: List[str] = arms

    def ground(self) -> Action:
        """
        Default resolver that returns a performable designator with the list of arms to be parked.

        :return: A performable designator
        """
        return self.Action(self.arms)