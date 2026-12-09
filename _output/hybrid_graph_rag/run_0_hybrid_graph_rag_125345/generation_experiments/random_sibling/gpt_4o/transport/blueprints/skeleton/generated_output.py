# Generated skeleton for TransportAction
# Method: Blueprint-based (no LLM)

class TransportAction(ActionDesignatorDescription):
    def __init__(self, targets: List[Pose], resolver=None):
        ...
    def ground(self) -> Action:
        ...
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target: Pose
        """
        
        Position at which the robot should look, given as 6D pose
        
        """
        @with_tree
        def perform(self) -> None:
            ...
        def to_sql(self) -> Base:
            ...
        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            ...

