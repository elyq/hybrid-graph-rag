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
        target_location: Pose
        """
        Target location to which the arm should be parked
        """
        @with_tree
        def perform(self) -> None:
            MoveJointsMotion(
                [robot_description.left_arm_joint, robot_description.right_arm_joint], 
                [self.target_location, self.target_location]
            ).resolve().perform()
        def to_sql(self) -> ORMParkArmsAction:
            return ORMParkArmsAction(self.arm)
        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs) -> Base:
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, arms: List[str], resolver=None):
        super().__init__(resolver)
        self.arms: List[str] = arms

    def ground(self) -> Action:
        return self.Action(self.arms[0], Pose())

    def __iter__(self):
        for arm in self.arms:
            yield self.Action(arm, Pose())