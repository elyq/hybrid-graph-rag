# pylint: skip-file
# type: ignore

# Generated: PickUpAction
# Exemplar: All
# Valid: True

from dataclasses import dataclass
from typing import Any, Union

# Assuming these are part of the verified framework APIs
from pycram.designators.action_designator import ActionDesignatorDescription
from pycram.designators.object_designator import ObjectPart
from pycram.motion import MoveTCPMotion, MoveGripperMotion
from pycram.utils import with_tree

@dataclass
class PickUpAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    """
    Action designator for picking up an object using a specified gripper.
    """

    @dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectPart.Object
        """
        Object designator describing the object to be picked up.
        """
        gripper: str
        """
        Gripper to be used for picking up the object.
        """

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> None:  # VERIFIED: Blueprint method
            """
            Perform the pick-up action by moving the gripper to the object's location,
            closing the gripper to grasp the object, and lifting it.
            """
            # Move the gripper to the object's location
            MoveTCPMotion(self.object_designator.part_pose, self.gripper).resolve().perform()
            # Close the gripper to grasp the object
            MoveGripperMotion(self.gripper, "close").resolve().perform()
            # Lift the object
            MoveTCPMotion(self.object_designator.part_pose, self.gripper, lift=True).resolve().perform()

        def to_sql(self) -> Any:  # VERIFIED: Blueprint method
            """
            Convert the action to its SQL representation.
            """
            # Implement SQL conversion logic here
            return {
                "object": self.object_designator,
                "gripper": self.gripper
            }

        def insert(self, session: Any, *args, **kwargs) -> Any:  # VERIFIED: Blueprint method
            """
            Insert the action into the database session.
            """
            action_data = self.to_sql()
            session.add(action_data)
            session.commit()
            return action_data

    def __init__(self, object_designator_description: Union[ObjectPart.Object, ObjectPart], gripper: str, resolver=None):  # VERIFIED: Blueprint method
        super(PickUpAction, self).__init__(resolver)
        self.object_designator_description = object_designator_description
        self.gripper = gripper

    def ground(self) -> Action:  # VERIFIED: Blueprint method
        """
        Ground the action designator to a specific action instance.
        """
        obj_desig = (
            self.object_designator_description
            if isinstance(self.object_designator_description, ObjectPart.Object)
            else self.object_designator_description.resolve()
        )
        return self.Action(obj_desig, self.gripper)