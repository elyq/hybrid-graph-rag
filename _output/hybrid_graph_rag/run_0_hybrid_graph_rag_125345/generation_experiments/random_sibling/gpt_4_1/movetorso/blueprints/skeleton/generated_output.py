# Generated skeleton for MoveTorsoAction
# Method: Blueprint-based (no LLM)

class MoveTorsoAction(ActionDesignatorDescription):
    def __init__(self, object_designator_description: ObjectPart, arms: List[str], resolver=None):
        ...
    def ground(self) -> Action:
        ...
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectPart.Object
        """
        
        Object designator describing the object that should be closed
        
        """
        arm: str
        """
        
        Arm that should be used for closing
        
        """
        def perform(self) -> Any:
            ...
        def to_sql(self) -> Base:
            ...
        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            ...

