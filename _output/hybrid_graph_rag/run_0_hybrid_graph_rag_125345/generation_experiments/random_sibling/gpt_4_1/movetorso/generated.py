# pylint: skip-file
# type: ignore

# Generated: MoveTorsoAction
# Exemplar: CloseAction
# Valid: True

class MoveTorsoAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        torso_position: float
        """
        Target position for the torso movement
        """
        torso_joint: str
        """
        Name of the torso joint to be moved
        """
        speed: float
        """
        Speed at which the torso should be moved
        """
        def perform(self) -> Any:
            MoveTorsoMotion(self.torso_position).resolve().perform()
        def to_sql(self) -> Base:
            raise NotImplementedError()
        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            raise NotImplementedError()

    def __init__(
        self, torso_position: float, speed: float, torso_joint: str, resolver=None
    ):
        super(MoveTorsoAction, self).__init__(resolver)
        self.torso_position: float = torso_position
        self.speed: float = speed
        self.torso_joint: str = torso_joint

    def ground(self) -> Action:
        return self.Action(
            torso_position=self.torso_position,
            torso_joint=self.torso_joint,
            speed=self.speed
        )