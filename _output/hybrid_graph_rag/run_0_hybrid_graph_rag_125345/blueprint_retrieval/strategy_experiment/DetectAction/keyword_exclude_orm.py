# Strategy: keyword_exclude_orm
# Target: DetectAction
# Result: WRONG (found candidate, but incorrect)
# Candidate: DetectAction.Action (score: 0.778)
# Reason: Inner class detected: 'DetectAction.Action' is nested within another class
# Time: 62.8ms
#
# Structural Features:
#   - has_module_defines: False
#   - has_valid_inheritance: True
#   - is_inner_class: True
#   - is_orm_class: False


    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator loosely describing the object, e.g. only type.
        """

    @with_tree
    def perform(self) -> Any:
        return (
            DetectingMotion(object_type=self.object_designator.type)
            .resolve()
            .perform()
        )

    def to_sql(self) -> Base:
        raise NotImplementedError()

    def insert(
        self, session: sqlalchemy.orm.session.Session, *args, **kwargs
    ) -> Base:
        raise NotImplementedError()