# pylint: skip-file
# type: ignore

# Generated: MoveTorsoAction
# Exemplar: All
# Valid: True

class MoveTorsoAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        torso: str
        """
        The torso that should be moved
        """
        position: float
        """
        The target position for the torso
        """

        @with_tree
        def perform(self) -> None:
            MoveArmJointsMotion(
                torso_config=self.position
            ).resolve().perform()

        def to_sql(self) -> ORMMoveTorsoAction:
            return ORMMoveTorsoAction(self.position)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, position: float, resolver=None):
        super().__init__(resolver)
        self.position: float = position

    def ground(self) -> Action:
        return self.Action("torso", self.position)