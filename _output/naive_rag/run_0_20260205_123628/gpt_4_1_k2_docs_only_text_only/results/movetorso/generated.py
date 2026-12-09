class movetorsoAction(ActionDesignatorDescription):
    """ActionDesignator to move the torso a bit down."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        amount: float  # Amount to move the torso down (in meters)

        @with_tree
        def perform(self) -> Any:
            # Move the torso joint down by the specified amount
            torso_joint = RobotDescription.current_robot_description.torso_joint
            current_position = get_joint_position(torso_joint)
            target_position = max(
                RobotDescription.current_robot_description.torso_joint_limits[0],
                current_position - abs(self.amount)
            )
            MoveTorsoAction({torso_joint: target_position}).perform()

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