class CuttingAction(ActionDesignatorDescription):
    """Description of the cutting action."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        fruit: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            # Call appropriate Motion classes like: SomeMotion(...).resolve().perform()
            MoveTCPMotion(target_location=self.fruit.resolve().pose).resolve().perform()
            CuttingMotion(object_to_cut=self.fruit).resolve().perform()

        def to_sql(self) -> ORMcuttingAction:
            return ORMcuttingAction(
                fruit=self.fruit,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            cutting_action = ORMcuttingAction(fruit=self.fruit.resolve())
            session.add(cutting_action)
            session.commit()
            return cutting_action


    def __init__(self, fruit_description: ObjectDesignatorDescription, resolver=None):
        super(CuttingAction, self).__init__(resolver)
        self.fruit_description = fruit_description

    def ground(self) -> Action:
        return self.Action(self.fruit_description.resolve())

    def __iter__(self):
        yield self.fruit_description