# pylint: skip-file
# type: ignore

# Generated: OpenAction
# Exemplar: All
# Valid: True

class OpenAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be opened
        """
        arm: str
        """
        Arm that should be used for opening
        """

        @with_tree
        def perform(self) -> None:
            MoveTCPMotion(
                self.object_designator.part_pose, self.arm
            ).resolve().perform()
            OpeningMotion(self.object_designator, self.arm).resolve().perform()

        def to_sql(self) -> Base:
            return ORMSetGripperAction(self.arm, "open")

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, object_designator_description: Union[ObjectDesignatorDescription, ObjectDesignatorDescription.Object], arms: List[str], resolver=None):
        super(OpenAction, self).__init__(resolver)
        self.object_designator_description = object_designator_description
        self.arms = arms

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )
        return self.Action(obj_desig, self.arms[0])