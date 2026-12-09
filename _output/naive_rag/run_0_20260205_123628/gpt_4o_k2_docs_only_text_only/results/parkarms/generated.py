class ParkArmsAction(ActionDesignatorDescription):
    """Description of the action to park the robot's arms."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        arm_side: Arms

        @with_tree
        def perform(self) -> Any:
            ParkArmsMotion(self.arm_side).resolve().perform()

        def to_sql(self) -> ORMParkArmsAction:
            return ORMParkArmsAction(
                arm_side=self.arm_side,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # Insert into DB through ORMClass
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, arm_side: Arms, resolver=None):
        super(ParkArmsAction, self).__init__(resolver)
        self.arm_side = arm_side

    def ground(self) -> Action:
        return self.Action(self.arm_side.resolve())

    def __iter__(self):
        yield self.arm_side