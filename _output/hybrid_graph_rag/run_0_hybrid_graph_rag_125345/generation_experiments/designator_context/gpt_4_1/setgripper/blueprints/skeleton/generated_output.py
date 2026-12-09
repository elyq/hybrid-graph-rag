# Generated skeleton for SetGripperAction
# Method: Blueprint-based (no LLM)

class SetGripperAction(ActionDesignatorDescription):
    def __init__(self, positions: List[float], resolver=None):
        ...
    def ground(self) -> Action:
        ...
    def __iter__(self):
        ...
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        position: float
        """
        
        Target position of the torso joint
        
        """
        @with_tree
        def perform(self) -> None:
            ...
        def to_sql(self):
            ...
        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            ...

