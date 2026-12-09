class mixingAction(ActionDesignatorDescription):
    """Description of the action to mix given ingredients."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        ingredients: list

        @with_tree
        def perform(self) -> Any:
            # Assume all ingredients are already in a bowl/container
            # The robot picks up a spoon, moves to the bowl, and performs a mixing motion
            spoon_desig = ObjectDesignatorDescription(names=["spoon"]).resolve()
            bowl_desig = ObjectDesignatorDescription(names=["bowl"]).resolve()

            # Pick up the spoon
            PickUpAction(object_designator_description=spoon_desig, arms=[Arms.RIGHT]).resolve().perform()

            # Move to the bowl
            bowl_pose = CostmapLocation(target=bowl_desig).resolve()
            NavigateAction(target_locations=[bowl_pose.pose]).resolve().perform()

            # Perform mixing motion
            MixingMotion(target_object=bowl_desig, arms=[Arms.RIGHT]).resolve().perform()

            # Optionally, put down the spoon
            PlaceAction(spoon_desig, target_locations=[bowl_pose.pose], arms=[Arms.RIGHT]).resolve().perform()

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