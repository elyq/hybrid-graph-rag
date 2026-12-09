class ParkArmsAction(ActionDesignatorDescription):
    """Description of the action to park the robot's arms."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        arm: Arms

        @with_tree
        def perform(self) -> Any:
            ParkArmsMotion(self.arm).resolve().perform()
            pass

        def to_sql(self) -> ORMparkarmsAction:
            return ORMparkarmsAction(
                arm=self.arm,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            session.add(self.to_sql())
            session.commit()


    def __init__(self, arm_description: Arms, resolver=None):
        super(ParkArmsAction, self).__init__(resolver)
        self.arm_description = arm_description

    def ground(self) -> Action:
        return self.Action(self.arm_description)

    def __iter__(self):
         yield self.arm_description