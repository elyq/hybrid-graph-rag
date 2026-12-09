class closeAction(ActionDesignatorDescription):
    """ActionDesignator for closing a door."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        door: Door

        @with_tree
        def perform(self) -> Any:
            # Perform the closing motion on the specified door
            return ClosingMotion(self.door).resolve().perform()

        def to_sql(self) -> ORMcloseAction:
            return ORMcloseAction(
                door=self.door,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_instance = self.to_sql()
            session.add(orm_instance)
            session.commit()
            return orm_instance

    def __init__(self, door: Door, resolver=None):
        super(closeAction, self).__init__(resolver)
        self.door = door

    def ground(self) -> Action:
        return self.Action(self.door.resolve())

    def __iter__(self):
        yield self.door