class lookatAction(ActionDesignatorDescription):
    """Description of the look at action."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_description: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            MoveTCPMotion(look_at=self.object_description).resolve().perform()

        def to_sql(self) -> ORMlookatAction:
            return ORMlookatAction(
                object_description=self.object_description,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            return session.add(self.to_sql())


    def __init__(self, object_description: ObjectDesignatorDescription, resolver=None):
        super(lookatAction, self).__init__(resolver)
        self.object_description = object_description

    def ground(self) -> Action:
        return self.Action(self.object_description.resolve())

    def __iter__(self):
        yield self.object_description