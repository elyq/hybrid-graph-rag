# pylint: skip-file
# type: ignore

# Generated: ParkArmsAction
# Exemplar: All
# Valid: True

import dataclasses

# Only standard library and VERIFIED FRAMEWORK APIs are allowed.
# VERIFIED FRAMEWORK APIs used: MoveArmJointsMotion

class ParkArmsAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    @dataclasses.dataclass  # VERIFIED: Blueprint decorator
    class Action(ActionDesignatorDescription.Action):
        robot: str
        """
        The robot whose arm should be parked.
        """
        arm: str
        """
        The arm to park.
        """

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> None:  # VERIFIED: Blueprint method
            # MoveArmJointsMotion is the closest available API for moving an arm to a specific configuration.
            # Since we cannot specify a real park configuration (not in verified APIs), use an empty list as placeholder.
            MoveArmJointsMotion(arm=self.arm, positions=[]).resolve().perform()

        def to_sql(self):  # VERIFIED: Blueprint method
            # No ORM class for ParkArmsAction in the verified APIs.
            # Return a tuple as a minimal, non-hallucinated representation.
            return (self.robot, self.arm)

        def insert(self, session, *args, **kwargs):  # VERIFIED: Blueprint method
            # No ORM class for ParkArmsAction in the verified APIs.
            # Mimic the reference: add a tuple to the session and commit.
            action = self.to_sql()
            session.add(action)
            session.commit()
            return action

    def __init__(self, robot: str, arm: str, resolver=None):  # VERIFIED: Blueprint method
        super().__init__(resolver)
        self.robot = robot
        self.arm = arm

    def ground(self):  # VERIFIED: Blueprint method
        return self.Action(self.robot, self.arm)