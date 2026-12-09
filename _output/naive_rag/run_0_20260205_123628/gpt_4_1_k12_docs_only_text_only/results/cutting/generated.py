class cuttingAction(ActionDesignatorDescription):
    """ActionDesignatorDescription for cutting a fruit."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        fruit: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            # Approach the fruit
            approach_pose = CostmapLocation(target=self.fruit, reachable_for=None, reachable_arm=Arms.RIGHT)
            NavigateActionDescription(target_location=approach_pose).resolve().perform()

            # Grasp a knife (assume knife is available and known)
            knife_desig = ObjectDesignatorDescription(names=["knife"])
            grasp_description = GraspDescription(ApproachDirection.FRONT, VerticalAlignment.NoAlignment, False)
            PickUpActionDescription(object_designator=knife_desig, arm=[Arms.RIGHT], grasp_description=grasp_description).resolve().perform()

            # Move knife above the fruit
            # (Assume a function to compute a pose above the fruit)
            above_fruit_pose = SemanticCostmapLocation("above", self.fruit.resolve(), knife_desig.resolve())
            MoveTCPMotion(target=above_fruit_pose, arm=Arms.RIGHT).resolve().perform()

            # Perform cutting motion (downward)
            CuttingMotion(target=self.fruit, arm=Arms.RIGHT).resolve().perform()

            # Optionally, place the knife back
            PlaceActionDescription(knife_desig, target_location=None, arm=[Arms.RIGHT]).resolve().perform()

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