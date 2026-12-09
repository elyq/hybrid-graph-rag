class parkarmsAction(ActionDesignatorDescription):
    """Description of the action to park the robot's arms."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        arms: Arms

        @with_tree
        def perform(self) -> Any:
            # Park the specified arms using the ParkArmsAction motion
            return ParkArmsAction(self.arms).perform()

        def to_sql(self) -> ORMparkarmsAction:
            return ORMparkarmsAction(
                arms=self.arms,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            obj = self.to_sql()
            session.add(obj)
            session.commit()
            return obj

    def __init__(self, arms: Arms, resolver=None):
        super(parkarmsAction, self).__init__(resolver)
        self.arms = arms

    def ground(self) -> Action:
        return self.Action(self.arms.resolve() if hasattr(self.arms, "resolve") else self.arms)

    def __iter__(self):
        yield self.arms