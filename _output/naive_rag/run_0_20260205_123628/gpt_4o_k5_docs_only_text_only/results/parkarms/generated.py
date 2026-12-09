class ParkArmsAction(ActionDesignatorDescription):
    """Description of the action to park the robot's arms."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        arms: Arms

        @with_tree
        def perform(self) -> Any:
            # Call the appropriate motion class to park the arms
            ParkArmsMotion(self.arms).resolve().perform()

        def to_sql(self) -> ORMParkArmsAction:
            return ORMParkArmsAction(
                arms=self.arms,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # Insert into DB through ORM class
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, arms_description: Arms, resolver=None):
        super(ParkArmsAction, self).__init__(resolver)
        self.arms_description = arms_description

    def ground(self) -> Action:
        return self.Action(self.arms_description.resolve())

    def __iter__(self):
        yield self.arms_description