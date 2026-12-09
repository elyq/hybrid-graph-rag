class parkarmsAction(ActionDesignatorDescription):
    """ActionDesignator for parking the robot's arms."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        arm: str  # e.g., "left", "right", or "both"

        @with_tree
        def perform(self) -> Any:
            # Call the ParkArmsAction motion for the specified arm(s)
            return ParkArmsAction(self.arm).resolve().perform()

        def to_sql(self) -> ORMparkarmsAction:
            return ORMparkarmsAction(
                arm=self.arm,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            obj = self.to_sql()
            session.add(obj)
            session.commit()
            return obj

    def __init__(self, arm: str, resolver=None):
        super(parkarmsAction, self).__init__(resolver)
        self.arm = arm

    def ground(self) -> Action:
        return self.Action(self.arm)

    def __iter__(self):
        yield self.arm