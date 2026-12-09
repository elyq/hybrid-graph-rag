# pylint: skip-file
# type: ignore

# Generated: CloseAction
# Exemplar: All
# Valid: True

class CloseAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectPart.Object
        """
        Object designator describing the object that should be closed
        """
        arm: str
        """
        Arm that should be used for closing the container
        """
        
        @with_tree
        def perform(self) -> None:
            MoveTCPMotion(
                self.object_designator.part_pose, self.arm
            ).resolve().perform()
            ClosingMotion(self.object_designator, self.arm).resolve().perform()

        def to_sql(self) -> ORMCloseAction:
            return ORMCloseAction(self.arm)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(
        self, object_designator_description: ObjectPart, arms: List[str], resolver=None
    ):
        super(CloseAction, self).__init__(resolver)
        self.object_designator_description: ObjectPart = object_designator_description
        self.arms: List[str] = arms

    def ground(self) -> Action:
        return self.Action(self.object_designator_description.resolve(), self.arms[0])

    def __iter__(self):
        ...