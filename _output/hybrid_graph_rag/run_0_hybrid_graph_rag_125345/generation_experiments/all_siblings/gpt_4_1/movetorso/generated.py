# pylint: skip-file
# type: ignore

# Generated: MoveTorsoAction
# Exemplar: All
# Valid: True

class MoveTorsoAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        height: float
        """
        The target height to which the torso should be moved
        """
        speed: float
        """
        The speed at which the torso should be moved
        """

        @with_tree
        def perform(self) -> None:
            MoveTorsoMotion(position=self.height).resolve().perform()

        def to_sql(self) -> ORMMoveTorsoAction:
            return ORMMoveTorsoAction(self.height)

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            action = super().insert(session)
            # Additional logic for inserting move torso action data goes here
            session.add(action)
            session.commit()
            return action

    def __init__(self, heights: List[float], speeds: List[float], resolver=None):
        super(MoveTorsoAction, self).__init__(resolver)
        self.heights: List[float] = heights
        self.speeds: List[float] = speeds

    def ground(self) -> Action:
        return self.Action(self.heights[0], self.speeds[0])

    def __iter__(self):
        for height, speed in zip(self.heights, self.speeds):
            yield self.Action(height, speed)