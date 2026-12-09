class ParkArmsAction(ActionDesignatorDescription):
    """Description of the action to park the robot's arms."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        arms: Arms

        @with_tree
        def perform(self) -> Any:
            ParkArmsMotion(self.arms).resolve().perform()
            pass

        def to_sql(self) -> ORMparkarmsAction:
            return ORMparkarmsAction(
                arms=self.arms,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            session.add(self.to_sql())
            session.commit()


    def __init__(self, arms: Arms, resolver=None):
        super(ParkArmsAction, self).__init__(resolver)
        self.arms = arms

    def ground(self) -> Action:
        return self.Action(self.arms)

    def __iter__(self):
        yield self.arms