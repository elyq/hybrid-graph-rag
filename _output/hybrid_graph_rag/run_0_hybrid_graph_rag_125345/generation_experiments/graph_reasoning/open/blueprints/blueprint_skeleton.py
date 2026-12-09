class CloseAction(ActionDesignatorDescription):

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
    def insert(
    def __init__(
        ...
    def ground(self) -> Action: