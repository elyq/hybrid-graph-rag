class PlaceAction(ActionDesignatorDescription):
    """Description of the action to place an object on a table."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription
        target_location: LocationDesignator
        arm: Arms

        @with_tree
        def perform(self) -> Any:
            # Perform the place action using the specified arm and target location
            PlaceActionDescription(
                object_designator=self.object_designator,
                target_location=self.target_location,
                arm=self.arm
            ).resolve().perform()

        def to_sql(self) -> ORMPlaceAction:
            # Convert the action to its ORM representation
            return ORMPlaceAction(
                object_designator=self.object_designator,
                target_location=self.target_location,
                arm=self.arm
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # Insert the action into the database
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, object_designator: ObjectDesignatorDescription, target_location: LocationDesignator, arm: Arms, resolver=None):
        super(PlaceAction, self).__init__(resolver)
        self.object_designator = object_designator
        self.target_location = target_location
        self.arm = arm

    def ground(self) -> Action:
        return self.Action(
            self.object_designator.resolve(),
            self.target_location.resolve(),
            self.arm
        )

    def __iter__(self):
        yield self.object_designator
        yield self.target_location
        yield self.arm