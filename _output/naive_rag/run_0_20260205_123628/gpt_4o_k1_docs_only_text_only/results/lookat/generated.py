class lookatAction(ActionDesignatorDescription):
    """Description of the action."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        # Parameters as dataclass fields with type hints
        object_to_look_at: ObjectDesignator

        @with_tree
        def perform(self) -> Any:
            # Call appropriate Motion classes like: LookAtMotion(...).resolve().perform()
            LookAtMotion(self.object_to_look_at).resolve().perform()

        def to_sql(self) -> ORMlookatAction:
            return ORMlookatAction(
                object_to_look_at=self.object_to_look_at,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # Insert into DB through ORMClass
            orm_instance = self.to_sql()
            session.add(orm_instance)
            session.commit()
            return orm_instance

    def __init__(self, object_description: ObjectDesignator, resolver=None):
        super(lookatAction, self).__init__(resolver)
        self.object_description = object_description

    def ground(self) -> Action:
        return self.Action(self.object_description.resolve())

    def __iter__(self):
        yield self.object_description