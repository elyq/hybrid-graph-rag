class PlaceAction(ActionDesignatorDescription):
    """Description of the place action."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_description: ObjectDesignatorDescription
        location_description: LocationDesignatorDescription
        arm: Arms

        @with_tree
        def perform(self) -> Any:
            MoveTCPMotion(self.object_description.resolve(), self.location_description.resolve(), self.arm).resolve().perform()
            ClosingMotion(self.arm).resolve().perform()

        def to_sql(self) -> ORMPlaceAction:
            return ORMPlaceAction(
                object_name=self.object_description.resolve().name,
                location_name=self.location_description.resolve().name,
                arm=self.arm,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            place_action = ORMPlaceAction(
                object_name=self.object_description.resolve().name,
                location_name=self.location_description.resolve().name,
                arm=self.arm,
            )
            session.add(place_action)
            session.commit()
            return place_action


    def __init__(self, object_description: ObjectDesignatorDescription, location_description: LocationDesignatorDescription, arm: Arms, resolver=None):
        super(PlaceAction, self).__init__(resolver)
        self.object_description = object_description
        self.location_description = location_description
        self.arm = arm

    def ground(self) -> Action:
        return self.Action(self.object_description, self.location_description, self.arm)

    def __iter__(self):
        yield self.object_description
        yield self.location_description