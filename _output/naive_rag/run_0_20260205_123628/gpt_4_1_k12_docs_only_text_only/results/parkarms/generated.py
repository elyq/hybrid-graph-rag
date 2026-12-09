class parkarmsAction(ActionDesignatorDescription):
    """ActionDesignator to park the robot's arms."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        arms: Arms

        @with_tree
        def perform(self) -> Any:
            return ParkArmsActionDescription(self.arms).resolve().perform()

        def to_sql(self) -> ORMparkarmsAction:
            return ORMparkarmsAction(
                arms=self.arms,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, arms: Arms, resolver=None):
        super(parkarmsAction, self).__init__(resolver)
        self.arms = arms

    def ground(self) -> Action:
        return self.Action(self.arms.resolve() if hasattr(self.arms, "resolve") else self.arms)

    def __iter__(self):
        yield self.arms