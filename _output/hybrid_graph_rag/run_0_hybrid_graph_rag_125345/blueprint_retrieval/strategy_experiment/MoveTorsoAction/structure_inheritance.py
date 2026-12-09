# Strategy: structure_inheritance
# Target: MoveTorsoAction
# Result: CORRECT
# Candidate: MoveTorsoAction (score: 1.000)
# Reason: Correct: name and structure valid
# Time: 95.2ms
#
# Structural Features:
#   - has_module_defines: True
#   - has_valid_inheritance: True
#   - is_inner_class: False
#   - is_orm_class: False


class MoveTorsoAction(ActionDesignatorDescription):

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):

        position: float
        """
        Target position of the torso joint
        """

        @with_tree
        def perform(self) -> None:
            MoveJointsMotion(
                [robot_description.torso_joint], [self.position]
            ).resolve().perform()

        def to_sql(self):
            return ORMMoveTorsoAction(self.position)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, positions: List[float], resolver=None):
        super().__init__(resolver)
        self.positions: List[float] = positions

    def ground(self) -> Action:
        return self.Action(self.positions[0])

    def __iter__(self):
        for position in self.positions:
            yield self.Action(position)