class lookatAction(ActionDesignatorDescription):
    """ActionDesignator for looking at an object."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            # Assuming there is a LookAtMotion that takes an object pose
            obj = self.object.resolve()
            return LookAtMotion(obj).resolve().perform()

        def to_sql(self) -> ORMlookatAction:
            return ORMlookatAction(
                object=self.object,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_instance = self.to_sql()
            session.add(orm_instance)
            session.commit()
            return orm_instance

    def __init__(self, object: ObjectDesignatorDescription, resolver=None):
        super(lookatAction, self).__init__(resolver)
        self.object = object

    def ground(self) -> Action:
        return self.Action(self.object.resolve())

    def __iter__(self):
        yield self.object