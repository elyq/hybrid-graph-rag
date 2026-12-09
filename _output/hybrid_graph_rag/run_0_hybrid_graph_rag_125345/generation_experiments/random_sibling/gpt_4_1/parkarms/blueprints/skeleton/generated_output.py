# Generated skeleton for ParkArmsAction
# Method: Blueprint-based (no LLM)

class ParkArmsAction(ActionDesignatorDescription):
    def __init__(self, object_designator_description: Union[ObjectDesignatorDescription, ObjectDesignatorDescription.Object], target_locations: List[Pose], arms: List[str], resolver=None):
        ...
    def ground(self) -> Action:
        ...
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        
        Object designator describing the object that should be place
        
        """
        arm: str
        """
        
        Arm that is currently holding the object
        
        """
        target_location: Pose
        """
        
        Pose in the world at which the object should be placed
        
        """
        @with_tree
        def perform(self) -> None:
            ...
        def to_sql(self) -> ORMParkArmsAction:
            ...
        def insert(self, session, *args, **kwargs) -> ORMParkArmsAction:
            ...

