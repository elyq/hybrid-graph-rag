# pylint: skip-file
# type: ignore

# Generated: CloseAction
# Exemplar: SetGripperAction
# Valid: True

class CloseAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        gripper: str
        """
        The gripper that should be closed
        """
        motion: str
        """
        The motion that should be set on the gripper
        """

        @with_tree
        def perform(self) -> None:
            MoveGripperMotion(
                gripper=self.gripper, motion="close"
            ).resolve().perform()

        def to_sql(self) -> Base:
            return ORMCloseAction(self.gripper, self.motion)

        def insert(
            self, session: sqlalchemy.orm.session.Session, *args, **kwargs
        ) -> Base:
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, grippers: List[str], motions: List[str], resolver=None):
        super(CloseAction, self).__init__(resolver)
        self.grippers: List[str] = grippers
        self.motions: List[str] = motions

    def ground(self) -> Action:
        return self.Action(self.grippers[0], "close")

    def __iter__(self):
        return iter([self.ground()])