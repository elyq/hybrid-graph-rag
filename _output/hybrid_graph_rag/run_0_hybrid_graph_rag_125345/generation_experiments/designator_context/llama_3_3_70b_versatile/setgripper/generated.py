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
        The gripper that should be set
        """
        gripper_state: str
        """
        The state that the gripper should be set to, for example 'open' or 'close'
        """
        @with_tree
        def perform(self) -> None:
            MoveGripperMotion(motion=self.motion, gripper=self.gripper).resolve().perform()
        def to_sql(self):
            return ORMSetGripperAction(self.gripper, self.gripper_state)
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
        gripper_desig = (
            self.gripper_designator_description
            if isinstance(
                self.gripper_designator_description, ObjectDesignatorDescription.Object
            )
            else self.gripper_designator_description.resolve()
        )

        return self.Action(gripper_desig, self.gripper_state)

    def __iter__(self):
        yield self