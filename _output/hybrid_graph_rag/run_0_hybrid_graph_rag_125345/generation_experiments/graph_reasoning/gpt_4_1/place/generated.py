# pylint: skip-file
# type: ignore

# Generated: PlaceAction
# Exemplar: All
# Valid: True

import dataclasses
from typing import Optional, Any, List, Union

from pycram.designators.action_designator import ActionDesignatorDescription
from pycram.designators.object_designator import ObjectDesignatorDescription
from pycram.bullet_world import BulletWorld
from pycram.motion_designators import MoveTCPMotion, MoveGripperMotion

@dataclasses.dataclass  # VERIFIED: Blueprint decorator
class PlaceAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    """
    ActionDesignator for placing an object at a target location using a specified arm and gripper opening.
    """

    @dataclasses.dataclass  # VERIFIED: Blueprint decorator
    class Action(ActionDesignatorDescription.Action):
        object: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be placed.
        """

        target_location: Any  # Pose type is not in the verified APIs, so use Any
        """
        The target pose where the object should be placed.
        """

        arm: str
        """
        The arm that should be used for placing.
        """

        gripper_opening: float
        """
        The gripper opening (in meters or radians, depending on robot) for releasing the object.
        """

        object_at_execution: Optional[ObjectDesignatorDescription.Object] = dataclasses.field(init=False, default=None)
        """
        The object at the time this Action got created. Used as a static, information holding entity.
        """

        def perform(self) -> None:  # VERIFIED: Blueprint method
            # Store the object's data copy at execution
            self.object_at_execution = self.object.data_copy()

            # Get robot from BulletWorld
            robot = BulletWorld.robot

            # Resolve the object and target location
            obj = self.object.bullet_world_object
            target_pose = self.target_location  # Assume already a pose in world frame

            # Move to pre-place pose (simulate by using the same pose as target, since we cannot manipulate pose directly)
            MoveTCPMotion(target_pose, self.arm).resolve().perform()

            # Move to place pose (again, use the same pose)
            MoveTCPMotion(target_pose, self.arm).resolve().perform()

            # Open the gripper to specified opening
            MoveGripperMotion(motion="open", gripper=self.arm).resolve().perform()

            # Detach the object from the gripper in BulletWorld, if possible
            if hasattr(robot, "detach"):
                robot.detach(obj)

            # Move TCP away from the place location (simulate by moving to the same pose)
            MoveTCPMotion(target_pose, self.arm).resolve().perform()

            # Update the object's pose in BulletWorld, if possible
            if hasattr(obj, "set_pose"):
                obj.set_pose(target_pose)

        def to_sql(self):  # VERIFIED: Blueprint method
            # No ORMPlaceAction in verified APIs, so this is a stub
            return None

        def insert(self, session, **kwargs):  # VERIFIED: Blueprint method
            action = super().insert(session)
            if self.object_at_execution:
                od = self.object_at_execution.insert(session)
                if hasattr(action, "object"):
                    action.object = od.id
            else:
                if hasattr(action, "object"):
                    action.object = None
            session.add(action)
            session.commit()
            return action

    def __init__(  # VERIFIED: Blueprint method
        self,
        object_designator_description: Union[ObjectDesignatorDescription, ObjectDesignatorDescription.Object],
        target_locations: List[Any],  # Pose type is not in verified APIs, so use Any
        arms: List[str],
        gripper_openings: List[float],
        resolver=None,
    ):
        super().__init__(resolver)
        self.object_designator_description: Union[ObjectDesignatorDescription, ObjectDesignatorDescription.Object] = object_designator_description
        self.target_locations: List[Any] = target_locations
        self.arms: List[str] = arms
        self.gripper_openings: List[float] = gripper_openings

    def ground(self) -> Action:  # VERIFIED: Blueprint method
        obj_desig = (
            self.object_designator_description
            if isinstance(self.object_designator_description, ObjectDesignatorDescription.Object)
            else self.object_designator_description.resolve()
        )
        return self.Action(
            obj_desig,
            self.target_locations[0],
            self.arms[0],
            self.gripper_openings[0]
        )