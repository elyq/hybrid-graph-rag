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
        The arm whose gripper should be set.
        """
        position: float
        """
        The target position to set the gripper to.
        """

        @with_tree
        def perform(self) -> None:
            MoveGripperMotion(motion=self.position, gripper=self.arm).resolve().perform()

        def to_sql(self):
            return ORMSetGripperAction(self.arm, self.position)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, gripper_states: List[float], arms: List[str], resolver=None):
        super(SetGripperAction, self).__init__(resolver)
        self.gripper_states: List[float] = gripper_states
        self.arms: List[str] = arms

    def ground(self) -> Action:
        return self.Action(self.arms[0], self.gripper_states[0])

    def __iter__(self):
        return iter([self.ground()])