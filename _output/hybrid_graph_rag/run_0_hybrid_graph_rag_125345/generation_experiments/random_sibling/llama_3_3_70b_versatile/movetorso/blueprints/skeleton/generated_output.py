# Generated skeleton for MoveTorsoAction
# Method: Blueprint-based (no LLM)

class MoveTorsoAction(ActionDesignatorDescription):
    def __init__(self, target_locations: List[Pose], resolver=None):
        ...
    def ground(self) -> Action:
        ...
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target_location: Pose
        """
        
        Location to which the robot should be navigated
        
        """
        @with_tree
        def perform(self) -> None:
            ...
        def to_sql(self) -> ORMMoveTorsoAction:
            ...
        def insert(self, session, *args, **kwargs) -> ORMMoveTorsoAction:
            ...

