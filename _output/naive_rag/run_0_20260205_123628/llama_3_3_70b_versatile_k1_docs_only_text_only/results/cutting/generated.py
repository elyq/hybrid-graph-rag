class cuttingAction(ActionDesignatorDescription):
    """Description of the action to cut a fruit."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        fruit: str

        @with_tree
        def perform(self) -> Any:
            MoveTCPMotion(target="cutting_tool", speed=0.1).resolve().perform()
            ClosingMotion(target="cutting_tool").resolve().perform()
            MoveTCPMotion(target="fruit", speed=0.1).resolve().perform()
            pass

        def to_sql(self) -> ORMcuttingAction:
            return ORMcuttingAction(
                fruit=self.fruit,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            session.add(ORMcuttingAction(fruit=self.fruit))
            session.commit()
            return self


    def __init__(self, fruit_description: str, resolver=None):
        super(cuttingAction, self).__init__(resolver)
        self.fruit_description = fruit_description

    def ground(self) -> Action:
        return self.Action(self.fruit_description)

    def __iter__(self):
        yield self.fruit_description