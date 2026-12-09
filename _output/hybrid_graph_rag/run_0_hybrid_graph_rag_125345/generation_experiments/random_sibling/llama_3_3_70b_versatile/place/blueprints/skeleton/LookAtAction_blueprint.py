# Node: LookAtAction
# ID: LookAtAction_blueprint
# Score: 1.0
# Source: sibling

class LookAtAction(ActionDesignatorDescription):

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target: Pose
        """
        Position at which the robot should look, given as 6D pose
        """

        @with_tree
        def perform(self) -> None:
            LookingMotion(target=self.target).resolve().perform()

        def to_sql(self) -> Base:
            raise NotImplementedError()

        def insert(
            self, session: sqlalchemy.orm.session.Session, *args, **kwargs
        ) -> Base:
            raise NotImplementedError()

    def __init__(self, targets: List[Pose], resolver=None):
        super(LookAtAction, self).__init__(resolver)
        self.targets: List[Pose] = targets

    def ground(self) -> Action:
        return self.Action(self.targets[0])