# pylint: skip-file
# type: ignore

# Generated: OpenAction
# Exemplar: SetGripperAction
# Valid: True

class OpenAction(ActionDesignatorDescription):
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
                gripper=self.gripper, motion="open"
            ).resolve().perform()
        def to_sql(self) -> Base:
            return ORMOpenAction(self.gripper, self.motion)
        def insert(
            self, session: sqlalchemy.orm.session.Session, *args, **kwargs
        ) -> Base:
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, grippers: List[str], motions: List[str], resolver=None):
        super(OpenAction, self).__init__(resolver)
        self.grippers: List[str] = grippers
        self.motions: List[str] = motions

    def ground(self) -> Action:
        return self.Action(self.grippers[0], "open")

    def __iter__(self):
        yield self.ground()