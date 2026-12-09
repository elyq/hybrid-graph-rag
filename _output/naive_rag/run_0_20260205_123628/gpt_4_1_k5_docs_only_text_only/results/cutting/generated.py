class cuttingAction(ActionDesignatorDescription):
    """Description of the action to cut a fruit."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        fruit: Any
        knife: Any = None
        arm: Any = None

        @with_tree
        def perform(self) -> Any:
            # Pick up the knife if not already in hand
            if self.knife is not None:
                PickUpActionDescription(object_designator=self.knife, arm=[self.arm]).resolve().perform()
            # Move to the fruit
            NavigateActionDescription(target_location=CostmapLocation(target=self.fruit, reachable_arm=self.arm)).resolve().perform()
            # Perform cutting motion
            CuttingMotion(object_designator=self.fruit, tool_designator=self.knife, arm=self.arm).resolve().perform()
            # Optionally, put down the knife
            if self.knife is not None:
                PlaceActionDescription(self.knife, target_location=None, arm=[self.arm]).resolve().perform()

        def to_sql(self) -> ORMcuttingAction:
            return ORMcuttingAction(
                fruit=self.fruit,
                knife=self.knife,
                arm=self.arm,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, fruit_description, knife_description=None, arm=None, resolver=None):
        super(cuttingAction, self).__init__(resolver)
        self.fruit_description = fruit_description
        self.knife_description = knife_description
        self.arm = arm

    def ground(self) -> Action:
        return self.Action(
            self.fruit_description.resolve(),
            self.knife_description.resolve() if self.knife_description else None,
            self.arm
        )

    def __iter__(self):
        yield self.fruit_description
        if self.knife_description:
            yield self.knife_description