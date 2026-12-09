class cuttingAction(ActionDesignatorDescription):
    """
    ActionDesignatorDescription for cutting a fruit.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        fruit: ObjectDesignatorDescription
        tool: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            # Move to the fruit
            NavigateActionDescription(target_location=CostmapLocation(target=self.fruit)).resolve().perform()
            # Pick up the cutting tool (e.g., knife)
            PickUpActionDescription(object_designator=self.tool, arm=[Arms.RIGHT]).resolve().perform()
            # Move the tool above the fruit
            MoveTCPMotion(target=self.fruit, arm=Arms.RIGHT, offset=[0, 0, 0.1]).resolve().perform()
            # Perform the cutting motion
            CuttingMotion(target=self.fruit, tool=self.tool, arm=Arms.RIGHT).resolve().perform()
            # Optionally, place the tool back
            PlaceActionDescription(self.tool, target_location=CostmapLocation(target=self.tool)).resolve().perform()

        def to_sql(self) -> ORMcuttingAction:
            return ORMcuttingAction(
                fruit=self.fruit,
                tool=self.tool,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, fruit: ObjectDesignatorDescription, tool: ObjectDesignatorDescription, resolver=None):
        super(cuttingAction, self).__init__(resolver)
        self.fruit = fruit
        self.tool = tool

    def ground(self) -> Action:
        return self.Action(self.fruit.resolve(), self.tool.resolve())

    def __iter__(self):
        yield self.fruit
        yield self.tool