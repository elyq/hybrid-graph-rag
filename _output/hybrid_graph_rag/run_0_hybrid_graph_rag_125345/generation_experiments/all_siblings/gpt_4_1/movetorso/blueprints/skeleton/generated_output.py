# Generated skeleton for MoveTorsoAction
# Method: Blueprint-based (no LLM)

class MoveTorsoAction(ActionDesignatorDescription):
    def __init__(self, grippers: List[str], motions: List[str], resolver=None):
        ...
    def ground(self) -> Action:
        ...
    def __iter__(self):
        ...
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        gripper: str
        """
        
        The gripper that should be set
        
        """
        motion: str
        """
        
        The motion that should be set on the gripper
        
        """
        @with_tree
        def perform(self) -> None:
            ...
        def to_sql(self) -> Base:
            ...
        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            ...

