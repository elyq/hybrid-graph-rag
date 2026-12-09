class mixingAction(ActionDesignatorDescription):
    """Description of the mixing action."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        ingredients: Any  # Should be a list or collection of ingredient objects

        @with_tree
        def perform(self) -> Any:
            # Example: Use a MixingMotion to mix the given ingredients
            return MixingMotion(self.ingredients).resolve().perform()

        def to_sql(self) -> ORMmixingAction:
            return ORMmixingAction(
                ingredients=self.ingredients,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, ingredients_description, resolver=None):
        super(mixingAction, self).__init__(resolver)
        self.ingredients_description = ingredients_description

    def ground(self) -> Action:
        return self.Action(self.ingredients_description.resolve())

    def __iter__(self):
        yield self.ingredients_description