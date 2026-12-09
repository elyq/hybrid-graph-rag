# pylint: skip-file
# type: ignore

# Generated: SetGripperAction
# Exemplar: All
# Valid: True

class SetGripperAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        gripper: str
        state: str
        """
        The desired state of the gripper, e.g., 'open' or 'closed'.
        The arm to which the gripper is attached.
        """
        @with_tree
        def perform(self) -> None:
            SetGripperMotion(
                gripper=self.gripper, state=self.state
            ).resolve().perform()

        def to_sql(self):
            return ORMSetGripperAction(self.gripper, self.state)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(
        self,
        gripper_state: str,
        arms: List[str],
        resolver=None,
    ):
        super(SetGripperAction, self).__init__(resolver)
        self.gripper_state: str = gripper_state
        self.arms: List[str] = arms

    def ground(self) -> Action:
        return self.Action(self.arms[0], self.gripper_state)

    def __iter__(self):
        ...