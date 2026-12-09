class PlaceAction(ActionDesignatorDescription):
    """Description of the place action."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_to_place: ObjectDesignatorDescription
        table: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            MoveTCPMotion(self.object_to_place.ground(), self.table.ground()).resolve().perform()
            pass

        def to_sql(self) -> ORMPlaceAction:
            return ORMPlaceAction(
                object_to_place=self.object_to_place,
                table=self.table,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            return session.add(ORMPlaceAction(
                object_to_place=self.object_to_place,
                table=self.table,
            ))


    def __init__(self, object_to_place: ObjectDesignatorDescription, table: ObjectDesignatorDescription, resolver=None):
        super(PlaceAction, self).__init__(resolver)
        self.object_to_place = object_to_place
        self.table = table

    def ground(self) -> Action:
        return self.Action(self.object_to_place, self.table)

    def __iter__(self):
        yield self.object_to_place
        yield self.table