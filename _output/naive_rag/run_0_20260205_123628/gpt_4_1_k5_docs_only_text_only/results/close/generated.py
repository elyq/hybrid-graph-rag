class closeAction(ActionDesignatorDescription):
    """ActionDesignator for closing a door."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        door: Any

        @with_tree
        def perform(self) -> Any:
            # Assume ClosingMotion is the appropriate motion class for closing a door
            return ClosingMotion(self.door).resolve().perform()

        def to_sql(self) -> ORMcloseAction:
            return ORMcloseAction(
                door=self.door,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            obj = self.to_sql()
            session.add(obj)
            session.commit()
            return obj

    def __init__(self, door, resolver=None):
        super(closeAction, self).__init__(resolver)
        self.door = door

    def ground(self) -> Action:
        return self.Action(self.door.resolve())

    def __iter__(self):
        yield self.door