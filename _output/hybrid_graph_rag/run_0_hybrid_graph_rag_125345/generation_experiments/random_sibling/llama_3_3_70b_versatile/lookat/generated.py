# pylint: skip-file
# type: ignore

# Generated: LookAtAction
# Exemplar: SetGripperAction
# Valid: True

class LookAtAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target_frame: str
        """
        The target frame to look at
        """
        target_pose: str
        """
        The target pose to look at
        """
        reference_frame: str
        """
        The reference frame for the look at action
        """
        @with_tree
        def perform(self) -> None:
            LookAtMotion(target=self.target_frame).resolve().perform()
        def to_sql(self) -> Base:
            return ORMSetLookAtAction(self.target_frame, self.duration)
        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            look_at_action = super().insert(session)
            session.add(look_at_action)
            session.commit()
            return look_at_action

    def __init__(self, target: str, duration: float, resolver=None):
        super(LookAtAction, self).__init__(resolver)
        self.target: str = target
        self.duration: float = duration

    def ground(self) -> Action:
        return self.Action(self.target, self.target, "world")

    def __iter__(self):
        yield self