class mixingAction(ActionDesignatorDescription):
    """Description of the action to mix ingredients."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        ingredients: List[ObjectDesignatorDescription]

        @with_tree
        def perform(self) -> Any:
            for ingredient in self.ingredients:
                PickUpAction(ingredient.resolve()).resolve().perform()
            MixingMotion(self.ingredients).resolve().perform()
            ParkArmsAction([Arms.BOTH]).resolve().perform()

        def to_sql(self) -> ORMmixingAction:
            return ORMmixingAction(
                ingredients=[ingredient.to_sql() for ingredient in self.ingredients],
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
        return self.Action([ingredient.resolve() for ingredient in self.ingredients_description])

    def __iter__(self):
        yield from self.ingredients_description