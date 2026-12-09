class movetorsoAction(ActionDesignatorDescription):
    """Description of the action to move the torso down."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        # Parameters as dataclass fields with type hints
        torso_joint: float

        @with_tree
        def perform(self) -> Any:
            # Call appropriate Motion classes
            MoveTorsoAction({RobotDescription.current_robot_description.torso_joint: self.torso_joint}).resolve().perform()

        def to_sql(self) -> ORMmovetorsoAction:
            # Return ORM representation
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
        super(movetorsoAction, self).__init__(resolver)
        self.torso_joint = torso_joint

    def ground(self) -> Action:
        return self.Action(self.torso_joint.resolve())

    def __iter__(self):
        yield self.torso_joint