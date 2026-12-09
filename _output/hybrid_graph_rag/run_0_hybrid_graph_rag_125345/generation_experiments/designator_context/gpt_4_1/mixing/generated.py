# pylint: skip-file
# type: ignore

# Generated: MixingAction
# Exemplar: All
# Valid: True

class MixingAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectPart.Object
        """
        Object designator describing the object that should be mixed.
        """
        arm: str
        """
        The arm that should be used for mixing.
        """
        tool: str
        """
        The tool to mix with.
        """
        technique: str
        """
        Technique used to mix the object.
        """
        object_at_execution: Optional[ObjectPart.Object] = None
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """
        duration: Optional[float] = None

        @with_tree
        def perform(self) -> None:
            MixingMotion(
                object_designator=self.object_designator,
                arm=self.arm,
                tool=self.tool,
                duration=self.duration,
            ).resolve().perform()

        def to_sql(self) -> ORMMixingAction:
            return ORMMixingAction(self.arm, self.tool)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            # Additional logic for inserting mixing action data goes here
            session.add(action)
            session.commit()
            return action

    def __init__(
        self,
        object_designator_description: ObjectPart,
        arms: List[str],
        tools: List[str],
        techniques: List[str],
        resolver=None,
    ):
        super(MixingAction, self).__init__(resolver)
        self.object_designator_description: ObjectPart = object_designator_description
        self.arms: List[str] = arms
        self.tools: List[str] = tools
        self.techniques: List[str] = techniques

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(self.object_designator_description, ObjectPart.Object)
            else self.object_designator_description.resolve()
        )
        return self.Action(
            obj_desig,
            self.arms[0],
            self.tools[0],
            self.techniques[0],
        )