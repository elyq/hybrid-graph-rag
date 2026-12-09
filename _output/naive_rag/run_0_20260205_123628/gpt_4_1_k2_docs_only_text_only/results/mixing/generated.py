class mixingAction(ActionDesignatorDescription):
    """Description of the mixing action."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        ingredients: List[Object]

        @with_tree
        def perform(self) -> Any:
            # Assume all ingredients are in a container and the robot uses a tool to mix them
            # Example: Use a MixingMotion to mix the ingredients
            MixingMotion(self.ingredients).resolve().perform()

        def to_sql(self) -> ORMmixingAction:
            return ORMmixingAction(
                ingredients=[ingredient.name for ingredient in self.ingredients],
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, ingredients_description: List[ObjectDesignatorDescription], resolver=None):
        super(mixingAction, self).__init__(resolver)
        self.ingredients_description = ingredients_description

    def ground(self) -> Action:
        return self.Action([desc.resolve() for desc in self.ingredients_description])

    def __iter__(self):
        yield from self.ingredients_description