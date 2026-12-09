class openAction(ActionDesignatorDescription):
    """Description of the action to open a container."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        container: Object

        @with_tree
        def perform(self) -> Any:
            # Assuming there is an OpeningMotion that takes the container as parameter
            return OpeningMotion(self.container).resolve().perform()

        def to_sql(self) -> ORMopenAction:
            return ORMopenAction(
                container=self.container,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, container_description: ObjectDesignatorDescription, resolver=None):
        super(openAction, self).__init__(resolver)
        self.container_description = container_description

    def ground(self) -> Action:
        return self.Action(self.container_description.resolve())

    def __iter__(self):
        yield self.container_description