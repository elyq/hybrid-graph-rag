class placeAction(ActionDesignatorDescription):
    """Description of the action to place an object on a table."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription
        table_designator: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            # Move to the table
            MoveTCPMotion(target=self.table_designator).resolve().perform()
            # Place the object on the table
            PlaceObjectMotion(object=self.object_designator, surface=self.table_designator).resolve().perform()
            # Open the gripper to release the object
            OpeningMotion(object=self.object_designator).resolve().perform()

        def to_sql(self) -> ORMplaceAction:
            return ORMplaceAction(
                object_designator=self.object_designator,
                table_designator=self.table_designator,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, object_description: ObjectDesignatorDescription, table_description: ObjectDesignatorDescription, resolver=None):
        super(placeAction, self).__init__(resolver)
        self.object_description = object_description
        self.table_description = table_description

    def ground(self) -> Action:
        return self.Action(
            self.object_description.resolve(),
            self.table_description.resolve()
        )

    def __iter__(self):
        yield self.object_description
        yield self.table_description