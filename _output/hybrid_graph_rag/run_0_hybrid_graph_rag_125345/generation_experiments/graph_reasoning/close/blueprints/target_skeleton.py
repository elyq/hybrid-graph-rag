# Generated skeleton for CloseAction
# Method: Blueprint-based (no LLM)
# Derived from: OpenAction (ref_idx=0)
# Structure preserved, implementations stripped to '...'

class CloseAction(ActionDesignatorDescription):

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
    def insert(
    def __init__(
        ...
    def ground(self) -> Action: