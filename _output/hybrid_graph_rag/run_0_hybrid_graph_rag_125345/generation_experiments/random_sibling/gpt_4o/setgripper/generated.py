# pylint: skip-file
# type: ignore

# Generated: SetGripperAction
# Exemplar: NavigateAction
# Valid: True

class SetGripperAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        gripper_state: str
        """
        Desired state of the gripper (e.g., 'open', 'closed')
        """
        
        @with_tree
        def perform(self) -> None:
            SetGripperMotion(self.gripper_state).resolve().perform()

        def to_sql(self) -> ORMSetGripperAction:
            return ORMSetGripperAction()

        def insert(self, session, *args, **kwargs) -> ORMSetGripperAction:
            # initialize gripper state
            gripper_state = GripperState(self.gripper_state)

            # add it to the database and get the primary key
            session.add(gripper_state)
            session.commit()

            # create the set gripper action orm object
            action = super().insert(session)

            # set foreign key
            action.gripper_state = gripper_state.id

            # add it to the db
            session.add(action)
            session.commit()

            return action

    def __init__(self, gripper_state: str, resolver=None):
        super(SetGripperAction, self).__init__(resolver)
        self.gripper_state: str = gripper_state

    def ground(self) -> Action:
        return self.Action(self.gripper_state)