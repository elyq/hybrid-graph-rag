class MoveTorsoAction(ActionDesignatorDescription):
    """Description of the action to move the torso down."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        torso_joint: float

        @with_tree
        def perform(self) -> Any:
            # Call appropriate Motion classes to move the torso
            MoveTorsoMotion({RobotDescription.current_robot_description.torso_joint: self.torso_joint}).resolve().perform()

        def to_sql(self) -> ORMmovetorsoAction:
            return ORMmovetorsoAction(
                torso_joint=self.torso_joint,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # Insert into DB through ORM class
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, torso_joint: float, resolver=None):
        super(MoveTorsoAction, self).__init__(resolver)
        self.torso_joint = torso_joint

    def ground(self) -> Action:
        return self.Action(self.torso_joint)

    def __iter__(self):
        yield self.torso_joint