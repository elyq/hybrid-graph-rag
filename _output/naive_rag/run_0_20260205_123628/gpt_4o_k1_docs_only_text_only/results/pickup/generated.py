class pickupAction(ActionDesignatorDescription):
    """Description of the action to pick up an object."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_description: ObjectDescription

        @with_tree
        def perform(self) -> Any:
            # Call appropriate Motion classes to perform the pickup action
            MoveTCPMotion(self.object_description.position).resolve().perform()
            ClosingMotion(self.object_description.grasp).resolve().perform()

        def to_sql(self) -> ORMpickupAction:
            return ORMpickupAction(
                object_description=self.object_description,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # Insert into DB through ORMpickupAction
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, object_description: ObjectDescription, resolver=None):
        super(pickupAction, self).__init__(resolver)
        self.object_description = object_description

    def ground(self) -> Action:
        return self.Action(self.object_description.resolve())

    def __iter__(self):
        yield self.object_description