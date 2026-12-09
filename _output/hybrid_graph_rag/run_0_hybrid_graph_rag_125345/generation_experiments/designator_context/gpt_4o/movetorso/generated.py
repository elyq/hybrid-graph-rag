# pylint: skip-file
# type: ignore

# Generated: MoveTorsoAction
# Exemplar: All
# Valid: True

class MoveTorsoAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        torso_position: float
        """
        The target position for the torso movement.
        """
        speed: float
        """
        The speed at which the torso should be moved.
        """
        direction: str
        """
        The direction in which the torso should be moved, e.g., 'up' or 'down'.
        """

        @with_tree
        def perform(self) -> None:
            # Create the keyword arguments
            kwargs = {}

            # Add move torso configuration
            kwargs["torso_config"] = self.torso_position

            MoveArmJointsMotion(**kwargs).resolve().perform()

        def to_sql(self) -> ORMMoveTorsoAction:
            return ORMMoveTorsoAction(self.torso_position)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, torso_position: float, resolver=None):
        super().__init__(resolver)
        self.torso_position: float = torso_position

    def ground(self) -> Action:
        return self.Action(self.torso_position)