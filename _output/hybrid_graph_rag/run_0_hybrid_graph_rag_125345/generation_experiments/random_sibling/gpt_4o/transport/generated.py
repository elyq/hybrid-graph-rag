# pylint: skip-file
# type: ignore

# Generated: TransportAction
# Exemplar: LookAtAction
# Valid: True

class TransportAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target: Pose
        """
        
        Position at which the robot should look, given as 6D pose
        
        """
        destination: Pose
        """
        Position to which the object should be transported, given as 6D pose
        """
        
        @with_tree
        def perform(self) -> None:
            TransportMotion(target=self.target).resolve().perform()

        def to_sql(self) -> Base:
            raise NotImplementedError()

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            raise NotImplementedError()

    def __init__(self, destinations: List[Pose], resolver=None):
        super(TransportAction, self).__init__(resolver)
        self.destinations: List[Pose] = destinations

    def ground(self) -> Action:
        return self.Action(self.destinations[0], self.destinations[1])