class closeAction(ActionDesignatorDescription):
    """Description of the action to close a door."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        door: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            # Resolve the door object
            door_obj = self.door.resolve()
            # Perform the closing motion
            ClosingMotion(door=door_obj).resolve().perform()

        def to_sql(self) -> ORMcloseAction:
            return ORMcloseAction(
                door=self.door.to_sql() if hasattr(self.door, "to_sql") else str(self.door),
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, door: ObjectDesignatorDescription, resolver=None):
        super(closeAction, self).__init__(resolver)
        self.door = door

    def ground(self) -> Action:
        return self.Action(self.door.resolve())

    def __iter__(self):
        yield self.door