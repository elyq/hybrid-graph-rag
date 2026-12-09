class lookatAction(ActionDesignatorDescription):
    """ActionDesignator for looking at an object."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object: Object

        @with_tree
        def perform(self) -> Any:
            # Use a LookAtMotion to orient the robot's head/camera towards the object
            return LookAtMotion(self.object).resolve().perform()

        def to_sql(self) -> ORMlookatAction:
            return ORMlookatAction(
                object_id=self.object.id,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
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