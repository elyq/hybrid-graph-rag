class lookatAction(ActionDesignatorDescription):
    """Description of the look at action."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_to_look_at: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            LookAtMotion(self.object_to_look_at).resolve().perform()

        def to_sql(self) -> ORMlookatAction:
            return ORMlookatAction(
                object_to_look_at=self.object_to_look_at,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            return session.add(self.to_sql())


    def __init__(self, object_description: ObjectDesignatorDescription, resolver=None):
        super(lookatAction, self).__init__(resolver)
        self.object_description = object_description

    def ground(self) -> Action:
        return self.Action(self.object_description)

    def __iter__(self):
        yield self.object_description