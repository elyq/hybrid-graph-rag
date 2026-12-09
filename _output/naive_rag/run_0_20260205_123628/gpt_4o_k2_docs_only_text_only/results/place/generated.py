class placeAction(ActionDesignatorDescription):
    """Description of the action to place an object on a table."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_to_place: ObjectDesignatorDescription
        target_location: LocationDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            # Perform the place action using the resolved object and location
            PlaceMotion(self.object_to_place.resolve(), self.target_location.resolve()).perform()

        def to_sql(self) -> ORMplaceAction:
            return ORMplaceAction(
                object_to_place=self.object_to_place,
                target_location=self.target_location,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # Insert into DB through ORMplaceAction
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, object_to_place: ObjectDesignatorDescription, target_location: LocationDesignatorDescription, resolver=None):
        super(placeAction, self).__init__(resolver)
        self.object_to_place = object_to_place
        self.target_location = target_location

    def ground(self) -> Action:
        return self.Action(self.object_to_place.resolve(), self.target_location.resolve())

    def __iter__(self):
        yield self.object_to_place
        yield self.target_location