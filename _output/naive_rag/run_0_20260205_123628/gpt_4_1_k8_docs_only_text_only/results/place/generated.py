class placeAction(ActionDesignatorDescription):
    """Description of the action to place an object on the table."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription
        table_designator: ObjectDesignatorDescription
        arm: Arms = Arms.RIGHT  # Default to right arm

        @with_tree
        def perform(self) -> Any:
            # Park both arms before starting
            ParkArmsActionDescription([Arms.BOTH]).resolve().perform()

            # Move to a position where the object can be placed on the table
            place_location = SemanticCostmapLocation("table_surface", self.table_designator.resolve(), self.object_designator.resolve()).resolve()
            approach_location = CostmapLocation(place_location, reachable_for=None, reachable_arm=[self.arm], object_in_hand=self.object_designator.resolve()).resolve()
            NavigateActionDescription(target_location=approach_location).resolve().perform()

            # Place the object on the table
            PlaceActionDescription(self.object_designator, target_location=place_location, arm=[self.arm]).resolve().perform()

            # Park both arms after placing
            ParkArmsActionDescription([Arms.BOTH]).resolve().perform()

        def to_sql(self) -> ORMplaceAction:
            return ORMplaceAction(
                object_designator=self.object_designator,
                table_designator=self.table_designator,
                arm=self.arm
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, object_designator: ObjectDesignatorDescription, table_designator: ObjectDesignatorDescription, arm: Arms = Arms.RIGHT, resolver=None):
        super(placeAction, self).__init__(resolver)
        self.object_designator = object_designator
        self.table_designator = table_designator
        self.arm = arm

    def ground(self) -> Action:
        return self.Action(
            self.object_designator.resolve(),
            self.table_designator.resolve(),
            self.arm
        )

    def __iter__(self):
        yield self.object_designator
        yield self.table_designator