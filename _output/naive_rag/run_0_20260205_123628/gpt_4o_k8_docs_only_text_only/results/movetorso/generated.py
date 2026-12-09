class MoveTorsoAction(ActionDesignatorDescription):
    """Description of the action to move the torso down."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        torso_joint: str
        position: float

        @with_tree
        def perform(self) -> Any:
            # Move the torso joint to the specified position
            MoveTorsoMotion({self.torso_joint: self.position}).resolve().perform()

        def to_sql(self) -> ORMMoveTorsoAction:
            return ORMMoveTorsoAction(
                torso_joint=self.torso_joint,
                position=self.position,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # Insert into DB through ORMMoveTorsoAction
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, torso_joint: str, position: float, resolver=None):
        super(MoveTorsoAction, self).__init__(resolver)
        self.torso_joint = torso_joint
        self.position = position

    def ground(self) -> Action:
        return self.Action(self.torso_joint, self.position)

    def __iter__(self):
        yield self.torso_joint
        yield self.position