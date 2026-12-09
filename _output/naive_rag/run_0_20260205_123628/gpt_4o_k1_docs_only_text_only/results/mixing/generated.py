class mixingAction(ActionDesignatorDescription):
    """Description of the action."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        ingredients: List[IngredientType]

        @with_tree
        def perform(self) -> Any:
            # TODO: Implement the mixing logic using appropriate Motion classes
            MixingMotion(self.ingredients).resolve().perform()

        def to_sql(self) -> ORMmixingAction:
            # TODO
            return ORMmixingAction(
                ingredients=self.ingredients,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # TODO: insert into DB through ORMClass
            pass

    def __init__(self, ingredients_description: List[IngredientType], resolver=None):
        super(mixingAction, self).__init__(resolver)
        self.ingredients_description = ingredients_description

    def ground(self) -> Action:
        return self.Action([ingredient.resolve() for ingredient in self.ingredients_description])

    def __iter__(self):
        yield from self.ingredients_description