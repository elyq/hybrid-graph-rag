# pylint: skip-file
# type: ignore

# Generated: MoveTorsoAction
# Exemplar: All
# Valid: True

class MoveTorsoAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        torso_position: str
        """
        The position that the torso should be moved to
        """
        @with_tree
        def perform(self) -> None:
            MoveTorsoMotion(torso_pose=self.torso_position).resolve().perform()
        def to_sql(self) -> ORMMoveTorsoAction:
            return ORMMoveTorsoAction(self.torso_position, self.motion)
        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, torso_position: str, resolver=None):
        super().__init__(resolver)
        self.torso_position: str = torso_position

    def ground(self) -> Action:
        return self.Action(self.torso_position)