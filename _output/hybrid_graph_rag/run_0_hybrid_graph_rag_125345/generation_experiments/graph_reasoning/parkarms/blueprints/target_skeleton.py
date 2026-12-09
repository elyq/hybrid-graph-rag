# Generated skeleton for ParkArmsAction
# Method: Blueprint-based (no LLM)
# Derived from: PlaceAction (ref_idx=1)
# Structure preserved, implementations stripped to '...'

class ParkArmsAction(ActionDesignatorDescription):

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
    def to_sql(self) -> ORMPlaceAction:
    def insert(self, session, *args, **kwargs) -> ORMPlaceAction:
    def __init__(
        ...
    def ground(self) -> Action: