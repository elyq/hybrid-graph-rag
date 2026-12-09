class pickupAction(ActionDesignatorDescription):
    """Description of the pickup action."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_description: ObjectDescription

        @with_tree
        def perform(self) -> Any:
            MoveTCPMotion(self.object_description).resolve().perform()
            ClosingMotion().resolve().perform()
            pass

        def to_sql(self) -> ORMpickupAction:
            return ORMpickupAction(
                object_description=self.object_description,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            return session.add(self.to_sql())

    def __init__(self, object_description: ObjectDescription, resolver=None):
        super(pickupAction, self).__init__(resolver)
        self.object_description = object_description

    def ground(self) -> Action:
        return self.Action(self.object_description.resolve())

    def __iter__(self):
        yield self.object_description