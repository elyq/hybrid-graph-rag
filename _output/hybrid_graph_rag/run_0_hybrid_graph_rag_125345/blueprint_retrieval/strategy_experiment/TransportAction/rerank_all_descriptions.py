# Strategy: rerank_all_descriptions
# Target: TransportAction
# Result: WRONG (found candidate, but incorrect)
# Candidate: CloseAction (score: 0.228)
# Reason: Name mismatch: 'CloseAction' vs 'TransportAction'
# Time: 213.5ms
#
# Structural Features:
#   - has_module_defines: True
#   - has_valid_inheritance: True
#   - is_inner_class: False
#   - is_orm_class: False


class CloseAction(ActionDesignatorDescription):

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectPart.Object
        """
        Object designator describing the object that should be closed
        """
        arm: str
        """
        Arm that should be used for closing
        """

        def perform(self) -> Any:
            MoveTCPMotion(
                self.object_designator.part_pose, self.arm
            ).resolve().perform()
            ClosingMotion(self.object_designator, self.arm).resolve().perform()

        def to_sql(self) -> Base:
            raise NotImplementedError()

        def insert(
            self, session: sqlalchemy.orm.session.Session, *args, **kwargs
        ) -> Base:
            raise NotImplementedError()

    def __init__(
        self, object_designator_description: ObjectPart, arms: List[str], resolver=None
    ):
        super(CloseAction, self).__init__(resolver)
        self.object_designator_description: ObjectPart = object_designator_description
        self.arms: List[str] = arms

    def ground(self) -> Action:
        return self.Action(self.object_designator_description.resolve(), self.arms[0])