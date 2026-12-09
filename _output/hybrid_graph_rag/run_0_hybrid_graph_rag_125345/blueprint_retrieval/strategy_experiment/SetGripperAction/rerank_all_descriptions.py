# Strategy: rerank_all_descriptions
# Target: SetGripperAction
# Result: CORRECT
# Candidate: SetGripperAction (score: 0.657)
# Reason: Correct: name and structure valid
# Time: 189.2ms
#
# Structural Features:
#   - has_module_defines: True
#   - has_valid_inheritance: True
#   - is_inner_class: False
#   - is_orm_class: False


class SetGripperAction(ActionDesignatorDescription):

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        gripper: str
        """
        The gripper that should be set
        """
        motion: str
        """
        The motion that should be set on the gripper
        """

        @with_tree
        def perform(self) -> None:
            MoveGripperMotion(
                gripper=self.gripper, motion=self.motion
            ).resolve().perform()

        def to_sql(self) -> Base:
            return ORMSetGripperAction(self.gripper, self.motion)

        def insert(
            self, session: sqlalchemy.orm.session.Session, *args, **kwargs
        ) -> Base:
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, grippers: List[str], motions: List[str], resolver=None):
        super(SetGripperAction, self).__init__(resolver)
        self.grippers: List[str] = grippers
        self.motions: List[str] = motions

    def ground(self) -> Action:
        return self.Action(self.grippers[0], self.motions[0])

    def __iter__(self):
        for parameter_combination in itertools.product(self.grippers, self.motions):
            yield self.Action(*parameter_combination)