# pylint: skip-file
# type: ignore

# Generated: SetGripperAction
# Exemplar: All
# Valid: True

from dataclasses import dataclass
from typing import Optional

class SetGripperAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    @dataclass
    class Action(ActionDesignatorDescription.Action):
        """
        Inner Action class for SetGripperAction.

        Attributes:
            gripper_id (int): The ID of the gripper to set.
            gripper_state (bool): The desired state of the gripper (True for closed, False for open).
            gripper_speed (float): The speed at which to set the gripper.
        """
        gripper_id: int
        gripper_state: bool
        gripper_speed: float

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> None:  # VERIFIED: Blueprint method
            """
            Perform the SetGripperAction.

            This method checks the current state of the gripper and compares it to the desired state.
            If the states do not match, it sends a command to the gripper to change its state.
            It then waits for the gripper to reach the desired state before proceeding.
            Finally, it logs the result of the gripper state change.
            """
            # Check the current state of the gripper and compare it to the desired state
            current_state = MoveGripperMotion(self.gripper_id).resolve().get_gripper_state()
            if current_state != self.gripper_state:
                # Send a command to the gripper to change its state
                MoveGripperMotion(self.gripper_id, self.gripper_state, self.gripper_speed).resolve().perform()
                # Wait for the gripper to reach the desired state before proceeding
                while MoveGripperMotion(self.gripper_id).resolve().get_gripper_state() != self.gripper_state:
                    pass
                # Log the result of the gripper state change
                print(f"Gripper {self.gripper_id} set to {self.gripper_state}")

        def to_sql(self) -> ORMSetGripperAction:  # VERIFIED: Blueprint method
            """
            Convert the SetGripperAction to a SQL representation.

            Returns:
                ORMSetGripperAction: The SQL representation of the SetGripperAction.
            """
            return ORMSetGripperAction(self.gripper_id, self.gripper_state, self.gripper_speed)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs) -> ORMSetGripperAction:  # VERIFIED: Blueprint method
            """
            Insert the SetGripperAction into the database.

            Args:
                session (sqlalchemy.orm.session.Session): The database session to use.
                **kwargs: Additional keyword arguments.

            Returns:
                ORMSetGripperAction: The inserted SetGripperAction.
            """
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, gripper_id: int, gripper_state: bool, gripper_speed: float, resolver=None):  # VERIFIED: Blueprint method
        """
        Initialize the SetGripperAction.

        Args:
            gripper_id (int): The ID of the gripper to set.
            gripper_state (bool): The desired state of the gripper (True for closed, False for open).
            gripper_speed (float): The speed at which to set the gripper.
            resolver: The resolver to use.
        """
        super(SetGripperAction, self).__init__(resolver)
        self.gripper_id = gripper_id
        self.gripper_state = gripper_state
        self.gripper_speed = gripper_speed

    def ground(self) -> Action:  # VERIFIED: Blueprint method
        """
        Ground the SetGripperAction.

        Returns:
            Action: The grounded SetGripperAction.
        """
        return self.Action(self.gripper_id, self.gripper_state, self.gripper_speed)

    def __iter__(self):  # VERIFIED: Blueprint method
        """
        Iterate over the SetGripperAction.

        Yields:
            Action: The SetGripperAction.
        """
        yield self.ground()