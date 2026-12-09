# Strategy: structure_inheritance
# Target: LookAtAction
# Result: CORRECT
# Candidate: LookAtAction (score: 1.000)
# Reason: Correct: name and structure valid
# Time: 16.6ms
#
# Structural Features:
#   - has_module_defines: True
#   - has_valid_inheritance: True
#   - is_inner_class: False
#   - is_orm_class: False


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