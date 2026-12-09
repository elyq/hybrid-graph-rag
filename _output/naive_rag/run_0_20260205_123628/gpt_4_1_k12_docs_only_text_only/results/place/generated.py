class placeAction(ActionDesignatorDescription):
    """ActionDesignator for placing an object on a table."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription
        table_designator: ObjectDesignatorDescription
        arm: Arms

        @with_tree
        def perform(self) -> Any:
            # Resolve the object and table
            obj = self.object_designator.resolve()
            table = self.table_designator.resolve()

            # Create a semantic location on the table for placing the object
            place_location = SemanticCostmapLocation("on_top", table, obj).resolve()

            # Move to the place location
            NavigateActionDescription(target_location=place_location, allow_ik_failures=True).resolve().perform()

            # Place the object using the specified arm
            PlaceActionDescription(
                object_designator=self.object_designator,
                target_location=place_location,
                arm=self.arm
            ).resolve().perform()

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

    def __init__(self, object_designator: ObjectDesignatorDescription, table_designator: ObjectDesignatorDescription, arm: Arms, resolver=None):
        super(placeAction, self).__init__(resolver)
        self.object_designator = object_designator
        self.table_designator = table_designator
        self.arm = arm

    def ground(self) -> Action:
        return self.Action(
            self.object_designator,
            self.table_designator,
            self.arm
        )

    def __iter__(self):
        yield self.object_designator
        yield self.table_designator