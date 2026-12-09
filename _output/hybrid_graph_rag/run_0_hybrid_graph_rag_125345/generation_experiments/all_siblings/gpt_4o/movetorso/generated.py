# pylint: skip-file
# type: ignore

# Generated: MoveTorsoAction
# Exemplar: All
# Valid: True

class MoveTorsoAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target_position: float
        """
        The target position to which the torso should be moved.
        """
        speed: float
        """
        The speed at which the torso should be moved.
        """
        
        @with_tree
        def perform(self) -> None:
            MoveTorsoMotion(
                height=self.target_position
            ).resolve().perform()

        def to_sql(self) -> ORMMoveTorsoAction:
            return ORMMoveTorsoAction(self.target_position)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            # Additional logic for inserting move torso action data goes here
            session.add(action)
            session.commit()
            return action

    def __init__(self, target_positions: List[float], resolver=None):
        super(MoveTorsoAction, self).__init__(resolver)
        self.target_positions: List[float] = target_positions

    def ground(self) -> Action:
        return self.Action(self.target_positions[0], speed=1.0)  # Assuming a default speed

    def __iter__(self):
        for position in self.target_positions:
            yield self.Action(position, speed=1.0)  # Assuming a default speed