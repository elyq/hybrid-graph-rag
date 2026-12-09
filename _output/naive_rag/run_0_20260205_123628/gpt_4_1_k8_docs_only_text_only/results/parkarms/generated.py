class parkarmsAction(ActionDesignatorDescription):
    """Parks the robot's arms."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        arms: Arms

        @with_tree
        def perform(self) -> Any:
            # Park the specified arms
            return ParkArmsAction(self.arms).perform()

        def to_sql(self) -> ORMparkarmsAction:
            return ORMparkarmsAction(
                arms=self.arms,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, arms_description: Arms, resolver=None):
        super(parkarmsAction, self).__init__(resolver)
        self.arms_description = arms_description

    def ground(self) -> Action:
        return self.Action(self.arms_description.resolve())

    def __iter__(self):
        yield self.arms_description