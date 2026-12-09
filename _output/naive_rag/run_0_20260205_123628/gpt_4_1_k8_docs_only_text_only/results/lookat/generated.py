class lookatAction(ActionDesignatorDescription):
    """Description of the look at action."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            # Resolve the object to look at
            target_object = self.object.resolve()
            # Perform the look at motion (assuming LookAtMotion exists)
            return LookAtMotion(target_object).resolve().perform()

        def to_sql(self) -> ORMlookatAction:
            return ORMlookatAction(
                object=self.object,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # Insert the action into the database
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, object: ObjectDesignatorDescription, resolver=None):
        super(lookatAction, self).__init__(resolver)
        self.object = object

    def ground(self) -> Action:
        return self.Action(self.object.resolve())

    def __iter__(self):
        yield self.object