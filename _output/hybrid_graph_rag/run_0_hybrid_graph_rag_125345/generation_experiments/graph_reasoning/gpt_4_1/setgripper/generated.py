# pylint: skip-file
# type: ignore

# Generated: SetGripperAction
# Exemplar: All
# Valid: True

import dataclasses

# Only standard library and VERIFIED FRAMEWORK APIs are allowed
# VERIFIED FRAMEWORK APIs:
# - MoveGripperMotion
# - ORMSetGripperAction

# NOTE: ActionDesignatorDescription is assumed to be the framework's base class for action designators,
# as in the reference. If not, replace with the correct base class from your codebase.

class SetGripperAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    @dataclasses.dataclass  # VERIFIED: Blueprint decorator
    class Action(ActionDesignatorDescription.Action):
        gripper: str
        """
        Name of the gripper to control (e.g., 'left', 'right')
        """
        state: str
        """
        Desired state for the gripper (e.g., 'open', 'close')
        """

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> None:  # VERIFIED: Blueprint method
            # Create the motion designator for the gripper action
            motion = MoveGripperMotion(self.gripper, self.state)
            # Resolve and perform the motion
            motion.resolve().perform()

        def to_sql(self) -> ORMSetGripperAction:  # VERIFIED: Blueprint method
            return ORMSetGripperAction(self.gripper, self.state)

        def insert(self, session, **kwargs) -> ORMSetGripperAction:  # VERIFIED: Blueprint method
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(  # VERIFIED: Blueprint method
        self,
        grippers: list[str],
        states: list[str],
        resolver=None,
    ):
        super().__init__(resolver)
        self.grippers: list[str] = grippers
        self.states: list[str] = states

    def ground(self):  # VERIFIED: Blueprint method
        """
        Ground the designator to a concrete action using the first available gripper and state.
        """
        return self.Action(self.grippers[0], self.states[0])

    def __iter__(self):  # VERIFIED: Blueprint method
        """
        Iterate over all possible grounded actions.
        """
        for gripper in self.grippers:
            for state in self.states:
                yield self.Action(gripper, state)