class parkarmsAction(ActionDesignatorDescription):
    """Parks the robot's arms in a safe, default position."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        arms: Any  # e.g., list of arms to park, or 'both'

        @with_tree
        def perform(self) -> Any:
            # Call the ParkArmsAction motion to park the specified arms
            return ParkArmsAction(self.arms).resolve().perform()

        def to_sql(self) -> ORMparkarmsAction:
            return ORMparkarmsAction(
                arms=self.arms,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            obj = self.to_sql()
            session.add(obj)
            session.commit()
            return obj

    def __init__(self, arms, resolver=None):
        super(parkarmsAction, self).__init__(resolver)
        self.arms = arms

    def ground(self) -> Action:
        return self.Action(self.arms.resolve() if hasattr(self.arms, "resolve") else self.arms)

    def __iter__(self):
        yield self.arms