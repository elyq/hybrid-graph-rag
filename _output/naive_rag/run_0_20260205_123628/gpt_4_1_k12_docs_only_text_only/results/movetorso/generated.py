class movetorsoAction(ActionDesignatorDescription):
    """ActionDesignator to move the robot's torso a bit down."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        amount: float  # Amount to move the torso down (in meters or radians, depending on robot)

        @with_tree
        def perform(self) -> Any:
            torso_joint = RobotDescription.current_robot_description.torso_joint
            # Move the torso down by the specified amount (negative value)
            MoveTorsoAction({torso_joint: -abs(self.amount)}).perform()

        def to_sql(self) -> ORMmovetorsoAction:
            return ORMmovetorsoAction(
                amount=self.amount,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            obj = self.to_sql()
            session.add(obj)
            session.commit()
            return obj

    def __init__(self, amount: float, resolver=None):
        super(movetorsoAction, self).__init__(resolver)
        self.amount = amount

    def ground(self) -> Action:
        return self.Action(self.amount)

    def __iter__(self):
        yield self.amount