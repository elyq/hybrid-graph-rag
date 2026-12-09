class closeAction(ActionDesignatorDescription):
    """Description of the action to close a door."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        door: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            # Call appropriate Motion classes to close the door
            ClosingMotion(self.door).resolve().perform()

        def to_sql(self) -> ORMcloseAction:
            return ORMcloseAction(
                door=self.door,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # Insert into DB through ORMClass
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, door_description: ObjectDesignatorDescription, resolver=None):
        super(closeAction, self).__init__(resolver)
        self.door_description = door_description

    def ground(self) -> Action:
        return self.Action(self.door_description.resolve())

    def __iter__(self):
        yield self.door_description