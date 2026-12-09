class mixingAction(ActionDesignatorDescription):
    """Description of the action to mix given ingredients."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        ingredients: typing.List[ObjectDesignatorDescription]

        @with_tree
        def perform(self) -> Any:
            # Assume all ingredients are already in a bowl/container
            # The robot picks up a spoon, moves to the bowl, and performs a mixing motion
            # This is a simplified example; in a real scenario, more checks and motions would be needed

            # Find the bowl among the ingredients
            bowl = None
            for obj in self.ingredients:
                resolved = obj.resolve()
                if hasattr(resolved, "type") and resolved.type == ObjectType.BOWL:
                    bowl = resolved
                    break

            if bowl is None:
                raise ValueError("No bowl found among ingredients to mix in.")

            # Pick up a spoon (assume a spoon object exists in the world)
            spoon_desig = ObjectDesignatorDescription(types=[ObjectType.SPOON]).resolve()
            PickUpAction(object_designator_description=spoon_desig, arms=[Arms.RIGHT]).resolve().perform()

            # Move to the bowl
            bowl_pose = CostmapLocation(target=bowl, reachable_for=ObjectDesignatorDescription(names=["pr2"]).resolve()).resolve()
            NavigateAction(target_locations=[bowl_pose.pose]).resolve().perform()

            # Perform mixing motion
            MixingMotion(target=bowl, arm=Arms.RIGHT).resolve().perform()

            # Optionally, place the spoon back
            PlaceAction(spoon_desig, target_locations=[bowl_pose.pose], arms=[Arms.RIGHT]).resolve().perform()

        def to_sql(self) -> ORMmixingAction:
            return ORMmixingAction(
                ingredients=[ingredient.to_sql() for ingredient in self.ingredients],
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, ingredients: typing.List[ObjectDesignatorDescription], resolver=None):
        super(mixingAction, self).__init__(resolver)
        self.ingredients = ingredients

    def ground(self) -> Action:
        return self.Action([ingredient.resolve() for ingredient in self.ingredients])

    def __iter__(self):
        yield from self.ingredients