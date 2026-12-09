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
            MoveGripperMotion(motion="close", gripper=self.arm).resolve().perform()
        def to_sql(self) -> ORMCloseAction:
            return ORMCloseAction(self.arm, self.object_designator)
        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs) -> Base:
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, object_designator_description: ObjectPart, arms: List[str], resolver=None):
        super(CloseAction, self).__init__(resolver)
        self.object_designator_description: ObjectPart = object_designator_description
        self.arms: List[str] = arms

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )

        return self.Action(obj_desig, self.arms[0])