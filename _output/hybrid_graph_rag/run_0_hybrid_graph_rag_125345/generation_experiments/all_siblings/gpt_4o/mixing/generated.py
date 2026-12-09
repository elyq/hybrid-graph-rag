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
                ingredients=self.ingredients,
                tool=self.tool,
                container=self.container
            ).resolve().perform()

        def to_sql(self):
            return ORMMixingAction(self.tool, self.duration)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(
        self,
        ingredients: List[str],
        mixing_tool: str,
        mixing_speed: float,
        resolver=None,
    ):
        super(MixingAction, self).__init__(resolver)
        self.ingredients: List[str] = ingredients
        self.mixing_tool: str = mixing_tool
        self.mixing_speed: float = mixing_speed

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )
        return self.Action(obj_desig, self.tools[0], self.target_containers[0])

    def __iter__(self):
        ...