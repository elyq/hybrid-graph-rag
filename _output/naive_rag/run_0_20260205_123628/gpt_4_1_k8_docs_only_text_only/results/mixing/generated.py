class mixingAction(ActionDesignatorDescription):
    """Description of the action."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        ingredients: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            # Assume the robot holds a tool and the ingredients are in a bowl/container
            # The mixing motion could be a repeated circular MoveTCPMotion over the bowl
            bowl = self.ingredients.resolve()
            # Move to bowl
            MoveTCPMotion(target=bowl.pose, approach=True).resolve().perform()
            # Perform mixing (e.g., 5 circles)
            for _ in range(5):
                MixingMotion(target=bowl.pose).resolve().perform()
            return True

        def to_sql(self) -> ORMMixingAction:
            return ORMMixingAction(
                ingredients=self.ingredients,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, ingredients: ObjectDesignatorDescription, resolver=None):
        super(mixingAction, self).__init__(resolver)
        self.ingredients = ingredients

    def ground(self) -> Action:
        return self.Action(self.ingredients.resolve())

    def __iter__(self):
        yield self.ingredients