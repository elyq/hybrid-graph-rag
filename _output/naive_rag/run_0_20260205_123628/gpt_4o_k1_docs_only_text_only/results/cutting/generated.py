class cuttingAction(ActionDesignatorDescription):
    """Description of the action to cut a fruit."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        fruit: str

        @with_tree
        def perform(self) -> Any:
            # TODO: Implement the cutting action using appropriate Motion classes
            # Example: GraspMotion(...).resolve().perform()
            #          CuttingMotion(...).resolve().perform()
            pass

        def to_sql(self) -> ORMcuttingAction:
            # TODO: Implement ORM conversion
            return ORMcuttingAction(
                fruit=self.fruit,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # TODO: Insert into DB through ORMcuttingAction
            pass

    def __init__(self, fruit_description: str, resolver=None):
        super(cuttingAction, self).__init__(resolver)
        self.fruit_description = fruit_description

    def ground(self) -> Action:
        return self.Action(self.fruit_description.resolve())

    def __iter__(self):
        yield self.fruit_description