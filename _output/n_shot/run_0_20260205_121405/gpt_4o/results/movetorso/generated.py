#! pylint: skip-file
# type: ignore

class MoveTorsoAction(ActionDesignatorDescription):
    """
    Moves the robot's torso to a specified height.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        height: float
        """
        The height to which the robot's torso should be moved.
        """

        @with_tree
        def perform(self) -> None:
            MoveTorsoMotion(height=self.height).resolve().perform()

        def to_sql(self) -> Base:
            raise NotImplementedError()

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            raise NotImplementedError()

    def __init__(self, heights: List[float], resolver=None):
        """
        Moves the torso of the robot to a specified height.

        :param heights: A list of possible heights to move the torso to.
        :param resolver: An alternative resolver that returns a performable designator for a list of possible heights.
        """
        super(MoveTorsoAction, self).__init__(resolver)
        self.heights: List[float] = heights

    def ground(self) -> Action:
        """
        Default resolver that returns a performable designator with the first entry in the list of possible heights.

        :return: A performable designator
        """
        return self.Action(self.heights[0])