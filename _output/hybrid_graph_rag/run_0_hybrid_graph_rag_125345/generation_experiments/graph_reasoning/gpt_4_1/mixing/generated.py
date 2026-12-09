# pylint: skip-file
# type: ignore

# Generated: MixingAction
# Exemplar: All
# Valid: True

import dataclasses
from typing import Optional, List

from MoveTCPMotion import MoveTCPMotion
from ObjectDesignatorDescription import Object, ObjectDesignatorDescription
from BulletWorld import BulletWorld

class MixingAction(ObjectDesignatorDescription):
    """
    ActionDesignator for mixing an object using a tool with a specified technique.
    """

    @dataclasses.dataclass  # VERIFIED: Blueprint decorator
    class Action(ObjectDesignatorDescription.Action):
        object: Object
        """
        Object designator describing the object to be mixed.
        """

        tool: Object
        """
        Object designator describing the tool to use for mixing.
        """

        mixing_technique: str
        """
        The mixing technique to use (e.g., 'circular', 'whisk', 'stir').
        """

        duration: float
        """
        Duration of the mixing action in seconds.
        """

        speed: float
        """
        Speed of the mixing motion (arbitrary units).
        """

        start_pose: Optional[List[float]]
        """
        Optional start pose for the tool (as a list of floats).
        """

        end_pose: Optional[List[float]]
        """
        Optional end pose for the tool (as a list of floats).
        """

        object_at_execution: Optional[Object] = dataclasses.field(init=False, repr=False, default=None)
        """
        The object at the time this Action got created. Used as a static, information holding entity.
        """

        def perform(self) -> None:  # VERIFIED: Blueprint method
            """
            Perform the mixing action by moving the tool to the start pose,
            executing the mixing motion, and moving to the end pose.
            """
            # Store the object's data copy at execution
            self.object_at_execution = self.object.data_copy()

            # Move tool to start_pose if provided
            if self.start_pose is not None:
                MoveTCPMotion(self.start_pose, self.tool).resolve().perform()

            # Generate a simple mixing sequence based on technique
            mixing_poses = []
            if self.mixing_technique == "circular":
                # Simulate 4 points of a circle in the object's frame
                import math
                center = [0.0, 0.0, 0.0]
                radius = 0.05  # 5cm
                for angle in [0, math.pi/2, math.pi, 3*math.pi/2]:
                    x = center[0] + radius * math.cos(angle)
                    y = center[1] + radius * math.sin(angle)
                    z = center[2]
                    pose = [x, y, z]
                    mixing_poses.append(pose)
            elif self.mixing_technique == "whisk":
                # Simulate up-down motion
                for dz in [0.0, 0.03, 0.0, -0.03]:
                    pose = [0.0, 0.0, dz]
                    mixing_poses.append(pose)
            else:
                # Default: simple back-and-forth
                for dx in [0.0, 0.05, -0.05, 0.0]:
                    pose = [dx, 0.0, 0.0]
                    mixing_poses.append(pose)

            # Perform the mixing sequence
            for pose in mixing_poses:
                MoveTCPMotion(pose, self.tool).resolve().perform()

            # Move tool to end_pose if provided
            if self.end_pose is not None:
                MoveTCPMotion(self.end_pose, self.tool).resolve().perform()

        def to_sql(self):  # VERIFIED: Blueprint method
            """
            No ORM class for MixingAction in the verified APIs.
            """
            # Not implemented due to missing ORM class in verified APIs
            return None

        def insert(self, session, **kwargs):  # VERIFIED: Blueprint method
            """
            No ORM class for MixingAction in the verified APIs.
            """
            # Not implemented due to missing ORM class in verified APIs
            return None

    def __init__(  # VERIFIED: Blueprint method
        self,
        object_designator_description,
        tool_designator_description,
        mixing_techniques: List[str],
        durations: List[float],
        speeds: List[float],
        start_poses: Optional[List[Optional[List[float]]]] = None,
        end_poses: Optional[List[Optional[List[float]]]] = None,
        resolver=None,
    ):
        super().__init__(resolver)
        self.object_designator_description = object_designator_description
        self.tool_designator_description = tool_designator_description
        self.mixing_techniques = mixing_techniques
        self.durations = durations
        self.speeds = speeds
        self.start_poses = start_poses if start_poses is not None else [None]
        self.end_poses = end_poses if end_poses is not None else [None]

    def ground(self) -> Action:  # VERIFIED: Blueprint method
        obj_desig = (
            self.object_designator_description
            if isinstance(self.object_designator_description, Object)
            else self.object_designator_description.resolve()
        )
        tool_desig = (
            self.tool_designator_description
            if isinstance(self.tool_designator_description, Object)
            else self.tool_designator_description.resolve()
        )
        return self.Action(
            obj_desig,
            tool_desig,
            self.mixing_techniques[0],
            self.durations[0],
            self.speeds[0],
            self.start_poses[0],
            self.end_poses[0],
        )