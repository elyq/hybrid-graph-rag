# pylint: skip-file
# type: ignore

# Generated: SetGripperAction
# Exemplar: All
# Valid: True

class SetGripperAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        gripper: str
        """
        The gripper that should be controlled, e.g., 'left' or 'right'
        """
        position: float
        """
        Target position for the gripper (e.g., open/close value)
        """
        @with_tree
        def perform(self) -> None:
            MoveGripperMotion(gripper=self.gripper, position=self.position).resolve().perform()
        def to_sql(self):
            return ORMSetGripperAction(self.gripper, self.position)
        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, gripper: str, position: float, resolver=None):
        super().__init__(resolver)
        self.gripper: str = gripper
        self.position: float = position

    def ground(self) -> Action:
        return self.Action(self.gripper, self.position)

    def __iter__(self):
        yield self