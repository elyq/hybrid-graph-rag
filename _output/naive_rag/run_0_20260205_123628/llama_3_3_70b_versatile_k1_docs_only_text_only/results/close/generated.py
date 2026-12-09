class closeAction(ActionDesignatorDescription):
    """Close the door."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        door_id: str

        @with_tree
        def perform(self) -> Any:
            ClosingMotion(door_id=self.door_id).resolve().perform()

        def to_sql(self) -> ORMcloseAction:
            return ORMcloseAction(
                door_id=self.door_id,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            return session.add(self.to_sql())


    def __init__(self, door_id: str, resolver=None):
        super(closeAction, self).__init__(resolver)
        self.door_id = door_id

    def ground(self) -> Action:
        return self.Action(self.door_id)

    def __iter__(self):
        yield self.door_id