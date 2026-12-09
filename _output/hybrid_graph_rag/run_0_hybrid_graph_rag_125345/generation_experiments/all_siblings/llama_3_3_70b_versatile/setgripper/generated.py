# pylint: skip-file
# type: ignore

# Generated: SetGripperAction
# Exemplar: All
# Valid: True

class SetGripperAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        arm: str
        """
        Arm that should be used for setting the gripper
        """
        gripper_state: str
        """
        State of the gripper, e.g. 'open' or 'close'
        """
        @with_tree
        def perform(self) -> None:
            MoveGripperMotion(motion=self.gripper_state, gripper=self.arm).resolve().perform()
        def to_sql(self):
            return ORMSetGripperAction(self.arm, self.gripper_state)
        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, gripper_state: str, arms: List[str], resolver=None):
        super().__init__(resolver)
        self.gripper_state: str = gripper_state
        self.arms: List[str] = arms

    def ground(self) -> Action:
        return self.Action(self.arms[0], self.gripper_state)

    def __iter__(self):
        pass