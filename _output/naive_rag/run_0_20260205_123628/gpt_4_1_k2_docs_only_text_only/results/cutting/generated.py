class cuttingAction(ActionDesignatorDescription):
    """Description of the action to cut a fruit."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        fruit: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            # Approach the fruit
            ApproachObjectMotion(self.fruit).resolve().perform()
            # Grasp a knife
            knife = ObjectDesignatorDescription(names=["knife"]).resolve()
            PickUpActionDescription(object_designator=knife, arm=[Arms.RIGHT]).resolve().perform()
            # Move knife to fruit
            MoveTCPMotion(target=self.fruit, tool=knife).resolve().perform()
            # Perform cutting motion
            CuttingMotion(target=self.fruit, tool=knife).resolve().perform()
            # Optionally, place the knife back
            PlaceActionDescription(knife, target_location=None, arm=[Arms.RIGHT]).resolve().perform()

        def to_sql(self) -> ORMcuttingAction:
            return ORMcuttingAction(
                fruit=self.fruit,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, fruit: ObjectDesignatorDescription, resolver=None):
        super(cuttingAction, self).__init__(resolver)
        self.fruit = fruit

    def ground(self) -> Action:
        return self.Action(self.fruit.resolve())

    def __iter__(self):
        yield self.fruit