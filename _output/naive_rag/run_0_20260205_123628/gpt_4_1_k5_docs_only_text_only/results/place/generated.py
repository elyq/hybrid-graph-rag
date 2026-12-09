class placeAction(ActionDesignatorDescription):
    """Description of the action to place an object on the table."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription
        table_designator: ObjectDesignatorDescription
        arm: Arms

        @with_tree
        def perform(self) -> Any:
            # Move to the table
            table_pose = SemanticCostmapLocation("on_top_of", self.table_designator.resolve(), self.object_designator.resolve())
            NavigateActionDescription(target_location=table_pose).resolve().perform()
            # Place the object
            PlaceActionDescription(
                object_designator=self.object_designator,
                target_location=table_pose,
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

    def __init__(self, object_description: ObjectDesignatorDescription, table_description: ObjectDesignatorDescription, arm: Arms, resolver=None):
        super(placeAction, self).__init__(resolver)
        self.object_description = object_description
        self.table_description = table_description
        self.arm = arm

    def ground(self) -> Action:
        return self.Action(
            self.object_description.resolve(),
            self.table_description.resolve(),
            self.arm
        )

    def __iter__(self):
        yield self.object_description
        yield self.table_description
        yield self.arm