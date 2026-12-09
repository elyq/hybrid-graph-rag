# pylint: skip-file
# type: ignore

# Generated: MoveTorsoAction
# Exemplar: DetectAction
# Valid: True

class MoveTorsoAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        torso_position: TorsoPositionDescription.Position
        """
        Position designator loosely describing the desired torso position, e.g. only height.
        """
        @with_tree
        def perform(self) -> Any:
            return (
                MovingTorso(position=self.torso_position.position)
                .resolve()
                .perform()
            )

        def to_sql(self) -> Base:
            raise NotImplementedError()

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            raise NotImplementedError()

    def __init__(self, torso_position: float, resolver=None):
        super(MoveTorsoAction, self).__init__(resolver)
        self.torso_position: float = torso_position

    def ground(self) -> Action:
        return self.Action(self.torso_position_designator.resolve())