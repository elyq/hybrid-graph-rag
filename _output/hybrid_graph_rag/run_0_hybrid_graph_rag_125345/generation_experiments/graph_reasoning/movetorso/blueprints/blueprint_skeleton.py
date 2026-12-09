class NavigateAction(ActionDesignatorDescription):

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target_location: Pose
        """
        Location to which the robot should be navigated
        """

    @with_tree
    def perform(self) -> None:
        ...
    def to_sql(self) -> ORMNavigateAction:
    def insert(self, session, *args, **kwargs) -> ORMNavigateAction:
    def __init__(self, target_locations: List[Pose], resolver=None):
        ...
    def ground(self) -> Action: