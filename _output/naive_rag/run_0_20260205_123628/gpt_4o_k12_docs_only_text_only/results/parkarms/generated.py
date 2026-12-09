class ParkArmsActionDescription(ActionDesignatorDescription):
    """Description of the action to park the robot's arms."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        arms: Arms

        @with_tree
        def perform(self) -> Any:
            ParkArmsAction(self.arms).perform()

        def to_sql(self) -> ORMparkarmsAction:
            return ORMparkarmsAction(
                arms=self.arms,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # Insert into DB through ORMClass
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, arms: Arms, resolver=None):
        super(ParkArmsActionDescription, self).__init__(resolver)
        self.arms = arms

    def ground(self) -> Action:
        return self.Action(self.arms)

    def __iter__(self):
        yield self.arms