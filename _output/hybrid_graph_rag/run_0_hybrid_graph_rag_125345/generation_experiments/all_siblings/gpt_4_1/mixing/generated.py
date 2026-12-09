# pylint: skip-file
# type: ignore

# Generated: MixingAction
# Exemplar: All
# Valid: True

class MixingAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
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
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = None
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """

        @with_tree
        def perform(self) -> None:
            MixingMotion(
                object_desig=self.object_designator,
                tool=self.tool,
                arm=self.arm,
                technique=self.technique,
            ).resolve().perform()

        def to_sql(self):
            return ORMMixingAction(self.arm, self.tool)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            # Additional logic for inserting mixing action data goes here
            session.add(action)
            session.commit()
            return action

    def __init__(
        self,
        object_designator_description: ObjectDesignatorDescription,
        arms: List[str],
        tools: List[str],
        techniques: List[str],
        resolver=None,
    ):
        super(MixingAction, self).__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = object_designator_description
        self.arms: List[str] = arms
        self.tools: List[str] = tools
        self.techniques: List[str] = techniques

    def ground(self) -> Action:
        return self.Action(
            self.object_designator_description.resolve(),
            self.arms[0],
            self.tools[0],
            self.techniques[0],
        )

    def __iter__(self):
        for arm in self.arms:
            for tool in self.tools:
                for technique in self.techniques:
                    yield self.Action(
                        self.object_designator_description.resolve(),
                        arm,
                        tool,
                        technique,
                    )