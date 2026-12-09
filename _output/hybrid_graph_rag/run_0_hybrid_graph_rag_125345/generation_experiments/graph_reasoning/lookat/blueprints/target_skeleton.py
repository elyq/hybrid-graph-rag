# Generated skeleton for LookAtAction
# Method: Blueprint-based (no LLM)
# Derived from: DetectAction (ref_idx=0)
# Structure preserved, implementations stripped to '...'

class LookAtAction(ActionDesignatorDescription):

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
    def insert(
    def __init__(
        ...
    def ground(self) -> Action: