class movetorsoAction(ActionDesignatorDescription):
    """Move the torso down by a specified amount."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        amount: float

        @with_tree
        def perform(self) -> Any:
            torso_joint = RobotDescription.current_robot_description.torso_joint
            MoveTorsoMotion({torso_joint: self.amount}).resolve().perform()

        def to_sql(self) -> ORMmovetorsoAction:
            return ORMmovetorsoAction(
                amount=self.amount,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            session.add(self.to_sql())
            session.commit()


    def __init__(self, amount: float, resolver=None):
        super(movetorsoAction, self).__init__(resolver)
        self.amount = amount

    def ground(self) -> Action:
        return self.Action(self.amount)

    def __iter__(self):
        yield self.amount