class MoveTorsoAction(ActionDesignatorDescription):
    """Description of the action to move the torso."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        torso_joint_position: float

        @with_tree
        def perform(self) -> Any:
            MoveTorsoMotion(self.torso_joint_position).resolve().perform()

        def to_sql(self) -> ORMMoveTorsoAction:
            return ORMMoveTorsoAction(
                torso_joint_position=self.torso_joint_position,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            return session.add(self.to_sql())


    def __init__(self, param_description: float, resolver=None):
        super(MoveTorsoAction, self).__init__(resolver)
        self.param_description = param_description

    def ground(self) -> Action:
        return self.Action(self.param_description)

    def __iter__(self):
        yield self.param_description