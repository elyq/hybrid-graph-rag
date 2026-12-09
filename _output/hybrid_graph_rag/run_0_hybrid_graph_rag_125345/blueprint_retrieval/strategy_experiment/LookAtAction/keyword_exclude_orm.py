# Strategy: keyword_exclude_orm
# Target: LookAtAction
# Result: WRONG (found candidate, but incorrect)
# Candidate: LookAtAction.Action (score: 0.788)
# Reason: Inner class detected: 'LookAtAction.Action' is nested within another class
# Time: 66.1ms
#
# Structural Features:
#   - has_module_defines: False
#   - has_valid_inheritance: True
#   - is_inner_class: True
#   - is_orm_class: False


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