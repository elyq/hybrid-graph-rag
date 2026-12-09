# pylint: skip-file
# type: ignore

# Generated: PlaceAction
# Exemplar: LookAtAction
# Valid: True

class PlaceAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target: Pose
        """
        Position at which the object should be placed, given as 6D pose
        """
        place_pose: Pose
        """
        Position at which the object should be placed, given as 6D pose
        """
        object_id: str
        """
        Unique identifier of the object to be placed
        """
        gripper_id: str
        """
        Unique identifier of the gripper used for placing
        """
        @with_tree
        def perform(self) -> None:
            PlacingMotion(target=self.target).resolve().perform()
        def to_sql(self) -> Base:
            raise NotImplementedError("PlaceAction does not support conversion to SQL")
        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            raise NotImplementedError()

    def __init__(self, targets: List[Pose], resolver=None):
        super(PlaceAction, self).__init__(resolver)
        self.targets: List[Pose] = targets

    def ground(self) -> Action:
        return self.Action(self.targets[0], self.targets[0], "object_id", "gripper_id")