# pylint: skip-file
# type: ignore

# Generated: ParkArmsAction
# Exemplar: All
# Valid: True

class ParkArmsAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        arm: str
        """
        The arm that should be parked
        """
        park_position: str
        """
        The position to which the arm should be parked (e.g., 'side', 'home')
        """
        @with_tree
        def perform(self) -> None:
            MoveJointsMotion(self.park_joints, self.arm).resolve().perform()
        def to_sql(self):
            raise NotImplementedError()
        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, object_designator_description: ObjectPart, arms: List[str], resolver=None):
        super().__init__(resolver)
        self.object_designator_description = object_designator_description
        self.arms: List[str] = arms

    def ground(self) -> Action:
        return self.Action()