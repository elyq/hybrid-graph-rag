# Strategy: rerank_all_descriptions
# Target: LookAtAction
# Result: WRONG (found candidate, but incorrect)
# Candidate: DetectAction (score: 0.343)
# Reason: Name mismatch: 'DetectAction' vs 'LookAtAction'
# Time: 217.0ms
#
# Structural Features:
#   - has_module_defines: True
#   - has_valid_inheritance: True
#   - is_inner_class: False
#   - is_orm_class: False


class DetectAction(ActionDesignatorDescription):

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

    def __init__(
        self, object_designator_description: ObjectDesignatorDescription, resolver=None
    ):
        super(DetectAction, self).__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = (
            object_designator_description
        )

    def ground(self) -> Action:
        return self.Action(self.object_designator_description.resolve())