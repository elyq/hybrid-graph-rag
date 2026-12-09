class placeAction(ActionDesignatorDescription):
    """Description of the action to place an object on a table."""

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

            # Get a suitable place pose on the table
            place_pose = GetPlacePoseMotion(obj, table).resolve().perform()

            # Move to the place pose and place the object
            PlaceObjectMotion(obj, place_pose, self.arm).resolve().perform()

        def to_sql(self) -> ORMplaceAction:
            return ORMplaceAction(
                object_designator=self.object_designator,
                table_designator=self.table_designator,
                arm=self.arm,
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
            self.object_designator.resolve(),
            self.table_designator.resolve(),
            self.arm
        )

    def __iter__(self):
        yield self.object_designator
        yield self.table_designator
        yield self.arm