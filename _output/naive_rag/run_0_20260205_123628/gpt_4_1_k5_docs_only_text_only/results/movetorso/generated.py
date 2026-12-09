class movetorsoAction(ActionDesignatorDescription):
    """ActionDesignator to move the robot's torso a bit down."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        amount: float  # The amount to move the torso down (in meters)

        @with_tree
        def perform(self) -> Any:
            torso_joint = RobotDescription.current_robot_description.torso_joint
            # Get current torso position
            current_position = pycram.robot.get_joint_state(torso_joint)
            # Move torso down by 'amount', but not below minimum
            min_position = RobotDescription.current_robot_description.torso_min
            new_position = max(current_position - self.amount, min_position)
            MoveTorsoAction({torso_joint: new_position}).perform()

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