class pickupAction(ActionDesignatorDescription):
    """Description of the action."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            # Use PickUpActionDescription to pick up the object
            PickUpActionDescription(
                object_designator=self.object_designator
            ).resolve().perform()

        def to_sql(self) -> ORMpickupAction:
            return ORMpickupAction(
                object_designator=self.object_designator
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_instance = self.to_sql()
            session.add(orm_instance)
            session.commit()
            return orm_instance

    def __init__(self, object_designator: ObjectDesignatorDescription, resolver=None):
        super(pickupAction, self).__init__(resolver)
        self.object_designator = object_designator

    def ground(self) -> Action:
        return self.Action(self.object_designator.resolve())

    def __iter__(self):
        yield self.object_designator