class MovetorsoAction(ActionDesignatorDescription):
    """
    Moves the torso of the robot to a position.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target_position: float
        """
        Position to which the torso should be moved
        """

        @with_tree
        def perform(self) -> None:
            MoveTorsoMotion(self.target_position).resolve().perform()

        def to_sql(self) -> ORMMovetorsoAction:
            return ORMMovetorsoAction(self.target_position)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs) -> ORMMovetorsoAction:
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, target_positions: List[float], resolver=None):
        """
        Moves the torso of the robot to a position.

        :param target_positions: A list of possible target positions for the torso.
        :param resolver: An alternative resolver that creates a performable designator from the list of possible parameter
        """
        super(MovetorsoAction, self).__init__(resolver)
        self.target_positions: List[float] = target_positions

    def ground(self) -> Action:
        """
        Default resolver that returns a performable designator with the first entry of possible target positions.

        :return: A performable designator
        """
        return self.Action(self.target_positions[0])