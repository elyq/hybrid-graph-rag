# Generated skeleton for OpenAction
# Method: Blueprint-based (no LLM)

class OpenAction(ActionDesignatorDescription):
    def __init__(self, object_designator_description: Union[ObjectDesignatorDescription, ObjectDesignatorDescription.Object], arms: List[str], target_locations: List[Pose], resolver=None):
        ...
    def ground(self) -> Action:
        ...
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        
        Object designator describing the object that should be transported.
        
        """
        arm: str
        """
        
        Arm that should be used
        
        """
        target_location: Pose
        """
        
        Target Location to which the object should be transported
        
        """
        @with_tree
        def perform(self) -> None:
            ...
        def to_sql(self) -> Base:
            ...
        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            ...

