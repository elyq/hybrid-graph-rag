class MoveTorsoAction(ActionDesignatorDescription):
    """Description of the action to move the torso."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        torso_joint_value: float

        @with_tree
        def perform(self) -> Any:
            MoveTorsoMotion(self.torso_joint_value).resolve().perform()
            pass

        def to_sql(self) -> ORMMoveTorsoAction:
            return ORMMoveTorsoAction(
                torso_joint_value=self.torso_joint_value,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            session.add(self.to_sql())
            session.commit()


    def __init__(self, torso_joint_value: float, resolver=None):
        super(MoveTorsoAction, self).__init__(resolver)
        self.torso_joint_value = torso_joint_value

    def ground(self) -> Action:
        return self.Action(self.torso_joint_value)

    def __iter__(self):
        yield self.torso_joint_value