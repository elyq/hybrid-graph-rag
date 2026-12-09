class closeAction(ActionDesignatorDescription):
    """Description of the close action."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        door_designator: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            ClosingMotion(self.door_designator.resolve()).resolve().perform()

        def to_sql(self) -> ORMcloseAction:
            return ORMcloseAction(
                door_name=self.door_designator.resolve().name,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            return session.add(self.to_sql())


    def __init__(self, door_description: ObjectDesignatorDescription, resolver=None):
        super(closeAction, self).__init__(resolver)
        self.door_description = door_description

    def ground(self) -> Action:
        return self.Action(self.door_description)

    def __iter__(self):
        yield self.door_description