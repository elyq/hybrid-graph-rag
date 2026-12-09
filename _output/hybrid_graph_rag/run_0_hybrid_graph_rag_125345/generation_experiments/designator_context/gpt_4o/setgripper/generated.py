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
        The gripper that should be used, e.g., 'left' or 'right'
        """
        position: float
        """
        Target position for the gripper, e.g., open or closed
        """
        
        @with_tree
        def perform(self) -> None:
            MoveGripperMotion(motion=self.position, gripper=self.gripper).resolve().perform()

        def to_sql(self):
            return ORMSetGripperAction(self.gripper, self.position)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)

            if self.object_designator:
                od = self.object_designator.insert(session)
                action.object = od.id
            else:
                action.object = None

            session.add(action)
            session.commit()
            return action

    def __init__(self, gripper: str, position: float, resolver=None):
        super().__init__(resolver)
        self.gripper = gripper
        self.position = position

    def ground(self) -> Action:
        return self.Action(self.gripper, self.position)

    def __iter__(self):
        yield self.gripper
        yield self.position