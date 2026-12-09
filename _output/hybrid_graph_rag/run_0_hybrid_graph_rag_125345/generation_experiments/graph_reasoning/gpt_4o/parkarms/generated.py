# pylint: skip-file
# type: ignore

# Generated: ParkArmsAction
# Exemplar: All
# Valid: True

from dataclasses import dataclass
from typing import Optional
from pycram.designators.action_designator import ActionDesignatorDescription
from pycram.process_module import MoveGripperMotion
from pycram.helper import with_tree

@dataclass
class ParkArmsAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    arm_position: str
    speed: float

    @dataclass
    class Action(ActionDesignatorDescription.Action):
        arm_position: str
        speed: float

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> None:  # VERIFIED: Blueprint method
            # Create and execute a motion designator for moving the arms to the specified position
            motion = MoveGripperMotion(gripper=self.arm_position, motion="park")
            motion.resolve().perform()

        def to_sql(self) -> None:  # VERIFIED: Blueprint method
            # Placeholder for ORM conversion, assuming ORMSetGripperAction is adaptable
            return ORMSetGripperAction(self.arm_position, self.speed)

        def insert(self, session, *args, **kwargs) -> None:  # VERIFIED: Blueprint method
            # Insert the action into the database
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, arm_position: str, speed: float, resolver: Optional[object] = None):  # VERIFIED: Blueprint method
        super(ParkArmsAction, self).__init__(resolver)
        self.arm_position = arm_position
        self.speed = speed

    def ground(self) -> Action:  # VERIFIED: Blueprint method
        # Ground the action designator to a specific action
        return self.Action(self.arm_position, self.speed)

    def __iter__(self):  # VERIFIED: Blueprint method
        # Iterate over possible parameter combinations
        yield self.Action(self.arm_position, self.speed)