class PlaceAction(ActionDesignatorDescription):
    """Description of the place action."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription
        target_location: LocationDesignatorDescription
        arm: Arms

        @with_tree
        def perform(self) -> Any:
            MoveMotion(self.target_location).resolve().perform()
            PlaceMotion(self.object_designator, self.arm).resolve().perform()

        def to_sql(self) -> ORMPlaceAction:
            return ORMPlaceAction(
                object_designator=self.object_designator,
                target_location=self.target_location,
                arm=self.arm,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            place_action = ORMPlaceAction(
                object_designator=self.object_designator,
                target_location=self.target_location,
                arm=self.arm,
            )
            session.add(place_action)
            session.commit()
            return place_action


    def __init__(self, object_description: ObjectDesignatorDescription, target_location: LocationDesignatorDescription, arm: Arms, resolver=None):
        super(PlaceAction, self).__init__(resolver)
        self.object_description = object_description
        self.target_location = target_location
        self.arm = arm

    def ground(self) -> Action:
        return self.Action(self.object_description.resolve(), self.target_location.resolve(), self.arm)

    def __iter__(self):
        yield self.object_description
        yield self.target_location
        yield self.arm