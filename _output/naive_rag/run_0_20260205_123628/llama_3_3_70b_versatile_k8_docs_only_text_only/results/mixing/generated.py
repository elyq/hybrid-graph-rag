class mixingAction(ActionDesignatorDescription):
    """Description of the mixing action."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        ingredients: list

        @with_tree
        def perform(self) -> Any:
            MoveTCPMotion(PoseStamped.from_list([0.5, 0.5, 0.5], [0, 0, 0, 1])).resolve().perform()
            CloseGripperMotion().resolve().perform()
            for ingredient in self.ingredients:
                PickUpMotion(ingredient).resolve().perform()
                MoveTCPMotion(PoseStamped.from_list([0.5, 0.5, 0.5], [0, 0, 0, 1])).resolve().perform()
                PlaceMotion(ingredient).resolve().perform()
            OpenGripperMotion().resolve().perform()

        def to_sql(self) -> ORMmixingAction:
            return ORMmixingAction(
                ingredients=self.ingredients,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            return session.add(ORMmixingAction(ingredients=self.ingredients))


    def __init__(self, ingredients_description: list, resolver=None):
        super(mixingAction, self).__init__(resolver)
        self.ingredients_description = ingredients_description

    def ground(self) -> Action:
        return self.Action(self.ingredients_description)

    def __iter__(self):
        yield self.ingredients_description