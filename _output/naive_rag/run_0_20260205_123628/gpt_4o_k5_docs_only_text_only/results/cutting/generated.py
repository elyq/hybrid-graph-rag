class cuttingAction(ActionDesignatorDescription):
    """Description of the action to cut a fruit."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        fruit: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            # Perform the cutting action using appropriate motions
            # Example: MoveTCPMotion(...).resolve().perform()
            # Example: CuttingMotion(...).resolve().perform()
            pass

        def to_sql(self) -> ORMcuttingAction:
            return ORMcuttingAction(
                fruit=self.fruit,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # Insert into DB through ORMClass
            pass

    def __init__(self, fruit_description: ObjectDesignatorDescription, resolver=None):
        super(cuttingAction, self).__init__(resolver)
        self.fruit_description = fruit_description

    def ground(self) -> Action:
        return self.Action(self.fruit_description.resolve())

    def __iter__(self):
        yield self.fruit_description