class lookatAction(ActionDesignatorDescription):
    """Description of the action to look at an object."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        # Parameters as dataclass fields with type hints
        object_designator: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            # Call appropriate Motion classes to look at the object
            LookAtMotion(self.object_designator).resolve().perform()

        def to_sql(self) -> ORMlookatAction:
            # Convert the action to a SQL representation
            return ORMlookatAction(
                object_designator=self.object_designator,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # Insert the action into the database through ORM class
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, object_description: ObjectDesignatorDescription, resolver=None):
        super(lookatAction, self).__init__(resolver)
        self.object_description = object_description

    def ground(self) -> Action:
        return self.Action(self.object_description.resolve())

    def __iter__(self):
        yield self.object_description