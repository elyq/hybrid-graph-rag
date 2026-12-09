# Generated skeleton for MoveTorsoAction
# Method: Blueprint-based (no LLM)

class MoveTorsoAction(ActionDesignatorDescription):
    def __init__(self, object_designator_description: ObjectDesignatorDescription, resolver=None):
        ...
    def ground(self) -> Action:
        ...
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        
        Object designator loosely describing the object, e.g. only type.
        
        """
        @with_tree
        def perform(self) -> Any:
            ...
        def to_sql(self) -> Base:
            ...
        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            ...

