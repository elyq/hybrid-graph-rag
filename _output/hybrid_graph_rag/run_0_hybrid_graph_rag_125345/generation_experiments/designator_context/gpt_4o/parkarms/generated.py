# pylint: skip-file
# type: ignore

# Generated: ParkArmsAction
# Exemplar: All
# Valid: True

class ParkArmsAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectPart.Object
        """
        Object designator describing the object that should be closed
        """
        arm: str
        """
        Arm that should be parked
        """
        position: Pose
        """
        Target position where the arm should be parked
        """
        
        @with_tree
        def perform(self) -> None:
            MoveJointsMotion(
                [robot_description.arm_joint], [self.position]
            ).resolve().perform()

        def to_sql(self) -> Base:
            raise NotImplementedError()

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)

            if self.arm_designator:
                ad = self.arm_designator.insert(
                    session,
                )
                action.arm = ad.id
            else:
                action.arm = None

            session.add(action)
            session.commit()
            return action

    def __init__(self, object_designator_description: ObjectPart, arms: List[str], resolver=None):
        super(ParkArmsAction, self).__init__(resolver)
        self.object_designator_description = object_designator_description
        self.arms = arms

    def ground(self) -> Action:
        return self.Action(self.object_designator_description, self.arms[0], self.position)