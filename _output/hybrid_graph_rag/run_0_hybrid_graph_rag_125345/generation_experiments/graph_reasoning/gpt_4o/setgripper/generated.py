# pylint: skip-file
# type: ignore

# Generated: SetGripperAction
# Exemplar: All
# Valid: True

from dataclasses import dataclass
from typing import Optional
from ActionDesignatorDescription import ActionDesignatorDescription
from MoveGripperMotion import MoveGripperMotion
from with_tree import with_tree

class SetGripperAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    """
    ActionDesignator for setting the state of a robot's gripper.
    """

    @dataclass
    class Action(ActionDesignatorDescription.Action):
        gripper_state: str
        arm: str

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> None:  # VERIFIED: Blueprint method
            """
            Perform the action of setting the gripper state.
            """
            # Determine which gripper to control based on the arm
            if self.arm == "left":
                gripper = "left_gripper"
            elif self.arm == "right":
                gripper = "right_gripper"
            else:
                raise ValueError(f"Invalid arm specified: {self.arm}")

            # Send command to the specified gripper to change its state
            MoveGripperMotion(gripper, self.gripper_state).resolve().perform()

        def to_sql(self) -> None:  # VERIFIED: Blueprint method
            """
            Convert the action to its SQL representation.
            """
            # Placeholder for SQL conversion logic
            pass

        def insert(self, session, *args, **kwargs) -> None:  # VERIFIED: Blueprint method
            """
            Insert the action into the database.
            """
            # Placeholder for database insertion logic
            pass

    def __init__(self, gripper_state: str, arm: str, resolver: Optional[object] = None):  # VERIFIED: Blueprint method
        """
        Initialize the SetGripperAction with the desired gripper state and arm.
        """
        super(SetGripperAction, self).__init__(resolver)
        self.gripper_state = gripper_state
        self.arm = arm

    def ground(self) -> Action:  # VERIFIED: Blueprint method
        """
        Ground the action designator to a specific action instance.
        """
        return self.Action(self.gripper_state, self.arm)

    def __iter__(self):  # VERIFIED: Blueprint method
        """
        Iterator for the action designator.
        """
        yield self.ground()