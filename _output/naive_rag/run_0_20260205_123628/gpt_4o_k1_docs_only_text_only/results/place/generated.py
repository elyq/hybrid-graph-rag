class placeAction(ActionDesignatorDescription):
    """Description of the action to place an object on a table."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_to_place: ObjectDesignatorDescription
        target_surface: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            # Call appropriate Motion classes to perform the place action
            MoveTCPMotion(self.object_to_place, self.target_surface).resolve().perform()
            ClosingMotion(self.object_to_place).resolve().perform()

        def to_sql(self) -> ORMplaceAction:
            return ORMplaceAction(
                object_to_place=self.object_to_place,
                target_surface=self.target_surface,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # Insert into DB through ORMplaceAction
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, object_to_place: ObjectDesignatorDescription, target_surface: ObjectDesignatorDescription, resolver=None):
        super(placeAction, self).__init__(resolver)
        self.object_to_place = object_to_place
        self.target_surface = target_surface

    def ground(self) -> Action:
        return self.Action(self.object_to_place.resolve(), self.target_surface.resolve())

    def __iter__(self):
        yield self.object_to_place
        yield self.target_surface