# Generated skeleton for MixingAction
# Method: Blueprint-based (no LLM)

class MixingAction(ActionDesignatorDescription):
    def __init__(self, object_designator_description: ObjectPart, arms: List[str], resolver=None):
        ...
    def ground(self) -> Action:
        ...
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectPart.Object
        """
        
        Object designator describing the object that should be opened
        
        """
        arm: str
        """
        
        Arm that should be used for opening the container
        
        """
        @with_tree
        def perform(self) -> Any:
            ...
        def to_sql(self) -> Base:
            ...
        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            ...

