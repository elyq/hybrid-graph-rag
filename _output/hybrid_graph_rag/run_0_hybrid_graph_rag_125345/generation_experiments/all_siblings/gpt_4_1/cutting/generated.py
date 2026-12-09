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
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = None
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """

        @with_tree
        def perform(self) -> None:
            CuttingMotion(
                object_desig=self.object_designator,
                arm=self.arm,
                target=None,
            ).resolve().perform()

        def to_sql(self):
            return ORMCuttingAction(self.arm, self.grasp)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            # Additional logic for inserting cutting action data goes here
            session.add(action)
            session.commit()
            return action

    def __init__(
        self,
        object_designator_description: ObjectDesignatorDescription,
        object_tool_designator_description: ObjectDesignatorDescription,
        arms: List[str],
        grasps: List[str],
        resolver=None,
    ):
        super(CuttingAction, self).__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = object_designator_description
        self.object_tool_designator_description: ObjectDesignatorDescription = object_tool_designator_description
        self.arms: List[str] = arms
        self.grasps: List[str] = grasps

    def ground(self) -> Action:
        return self.Action(
            self.object_designator_description.ground(),
            self.object_tool_designator_description.ground(),
            self.arms[0],
            self.grasps[0],
        )

    def __iter__(self):
        yield self