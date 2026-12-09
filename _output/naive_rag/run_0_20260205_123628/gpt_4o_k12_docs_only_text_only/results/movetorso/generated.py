class MoveTorsoAction(ActionDesignatorDescription):
    """Description of the action to move the torso down."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        # Parameters as dataclass fields with type hints
        torso_joint: str
        position: float

        @with_tree
        def perform(self) -> Any:
            # Call appropriate Motion classes
            MoveTorsoMotion({self.torso_joint: self.position}).resolve().perform()

        def to_sql(self) -> ORMMoveTorsoAction:
            # Convert action to ORM representation
            return ORMMoveTorsoAction(
                torso_joint=self.torso_joint,
                position=self.position,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # Insert into DB through ORM class
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, torso_joint_description: str, position_description: float, resolver=None):
        super(MoveTorsoAction, self).__init__(resolver)
        self.torso_joint_description = torso_joint_description
        self.position_description = position_description

    def ground(self) -> Action:
        return self.Action(self.torso_joint_description.resolve(), self.position_description.resolve())

    def __iter__(self):
        yield self.torso_joint_description
        yield self.position_description