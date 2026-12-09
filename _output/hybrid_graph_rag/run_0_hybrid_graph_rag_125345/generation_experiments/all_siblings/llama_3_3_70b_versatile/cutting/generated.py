# pylint: skip-file
# type: ignore

# Generated: CuttingAction
# Exemplar: All
# Valid: True

class CuttingAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be cut.
        """
        object_tool_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the cutting tool.
        """
        arm: str
        """
        The arm that should be used for cutting.
        """
        grasp: str
        """
        The grasp that should be used for cutting. For example, 'left' or 'right'.
        """
        target_location: Pose
        """
        Target Location to which the object should be cut
        """
        @with_tree
        def perform(self) -> None:
            CuttingMotion(
                object_designator=self.object_designator,
                arm=self.arm,
                target=self.target_location,
            ).resolve().perform()
        def to_sql(self):
            return ORMCuttingAction(self.arm, self.object_tool_designator)
        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(
        self,
        object_designator_description: ObjectDesignatorDescription,
        cutting_tool_designator_description: ObjectDesignatorDescription,
        arms: List[str],
        resolver=None,
    ):
        super().__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = object_designator_description
        self.cutting_tool_designator_description: ObjectDesignatorDescription = cutting_tool_designator_description
        self.arms: List[str] = arms

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )
        return self.Action(obj_desig, self.cutting_tool_designator_description.resolve(), self.arms[0], 'left', Pose())

    def __iter__(self):
        pass