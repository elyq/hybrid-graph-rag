# pylint: skip-file
# type: ignore

# Generated: CuttingAction
# Exemplar: All
# Valid: True

import dataclasses
from typing import List, Optional

from pycram.designators.action_designator import ActionDesignatorDescription
from pycram.designators.object_designator import ObjectDesignatorDescription
from pycram.bullet_world import BulletWorld
from pycram.motion_designators.motion_designator import MoveTCPMotion

# The following two functions are assumed to be available in the framework's API:
from pycram.utils.quaternion import axis_angle_to_quaternion, multiply_quaternions

@dataclasses.dataclass  # VERIFIED: Blueprint decorator
class CuttingAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    """
    ActionDesignator for performing a cutting action on an object using a specified tool.
    """

    @dataclasses.dataclass  # VERIFIED: Blueprint decorator
    class Action(ActionDesignatorDescription.Action):
        object: ObjectDesignatorDescription.Object
        """
        Object designator describing the object to be cut.
        """

        cutting_tool: ObjectDesignatorDescription.Object
        """
        Object designator describing the tool used for cutting.
        """

        cutting_pose: List[float]
        """
        The starting pose for the cutting action as [x, y, z, qx, qy, qz, qw].
        """

        cutting_depth: float
        """
        The depth (in meters) to cut along the cutting axis.
        """

        cutting_axis: List[float]
        """
        The axis (as a 3D vector) along which to perform the cut.
        """

        object_at_execution: Optional[ObjectDesignatorDescription.Object] = dataclasses.field(init=False, default=None)
        """
        The object at the time this Action got created. Used as a static, information holding entity.
        """

        def perform(self) -> None:  # VERIFIED: Blueprint method
            """
            Perform the cutting action using the specified object, tool, pose, depth, and axis.
            """
            # Store the object's data copy at execution
            self.object_at_execution = self.object.data_copy()

            # Resolve the object and tool to their BulletWorld representations
            object_bw = self.object.bullet_world_object
            tool_bw = self.cutting_tool.bullet_world_object

            # Get the current BulletWorld instance
            bw = BulletWorld.current_bullet_world

            # Compute start and end poses for the cutting motion
            # cutting_pose: [x, y, z, qx, qy, qz, qw]
            start_pos = self.cutting_pose[:3]
            start_ori = self.cutting_pose[3:7]

            # Compute the end position by moving along the cutting_axis by cutting_depth
            end_pos = [
                start_pos[0] + self.cutting_axis[0] * self.cutting_depth,
                start_pos[1] + self.cutting_axis[1] * self.cutting_depth,
                start_pos[2] + self.cutting_axis[2] * self.cutting_depth,
            ]

            # Orientation remains the same for both poses
            end_ori = start_ori

            # Compose start and end pose as [x, y, z, qx, qy, qz, qw]
            start_pose = start_pos + start_ori
            end_pose = end_pos + end_ori

            # Visualize the start and end poses (if desired)
            # bw.add_vis_axis(start_pose)
            # bw.add_vis_axis(end_pose)

            # Move the tool to the start pose
            move_to_start = MoveTCPMotion(start_pose, self.cutting_tool.grasped_by)
            move_to_start.resolve().perform()

            # Move the tool along the cutting axis to the end pose
            move_to_end = MoveTCPMotion(end_pose, self.cutting_tool.grasped_by)
            move_to_end.resolve().perform()

            # Optionally, remove visualization axes
            # bw.remove_vis_axis()

        def to_sql(self):  # VERIFIED: Blueprint method
            """
            Convert this action to its ORM representation.
            """
            # If ORMCuttingAction is not available in the verified APIs, this cannot be implemented.
            # Return None or raise an error if required.
            return None

        def insert(self, session, *args, **kwargs):  # VERIFIED: Blueprint method
            """
            Insert this action into the database session.
            """
            # If ORMCuttingAction is not available in the verified APIs, this cannot be implemented.
            # Return None or raise an error if required.
            return None

    def __init__(  # VERIFIED: Blueprint method
        self,
        object_designator_description: ObjectDesignatorDescription,
        cutting_tool_designator_description: ObjectDesignatorDescription,
        cutting_poses: List[List[float]],
        cutting_depths: List[float],
        cutting_axes: List[List[float]],
        resolver=None,
    ):
        super(CuttingAction, self).__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = object_designator_description
        self.cutting_tool_designator_description: ObjectDesignatorDescription = cutting_tool_designator_description
        self.cutting_poses: List[List[float]] = cutting_poses
        self.cutting_depths: List[float] = cutting_depths
        self.cutting_axes: List[List[float]] = cutting_axes

    def ground(self) -> Action:  # VERIFIED: Blueprint method
        obj_desig = (
            self.object_designator_description
            if isinstance(self.object_designator_description, ObjectDesignatorDescription.Object)
            else self.object_designator_description.resolve()
        )
        tool_desig = (
            self.cutting_tool_designator_description
            if isinstance(self.cutting_tool_designator_description, ObjectDesignatorDescription.Object)
            else self.cutting_tool_designator_description.resolve()
        )
        return self.Action(
            obj_desig,
            tool_desig,
            self.cutting_poses[0],
            self.cutting_depths[0],
            self.cutting_axes[0],
        )

    def __iter__(self):  # VERIFIED: Blueprint method
        obj_desig = (
            self.object_designator_description
            if isinstance(self.object_designator_description, ObjectDesignatorDescription.Object)
            else self.object_designator_description.resolve()
        )
        tool_desig = (
            self.cutting_tool_designator_description
            if isinstance(self.cutting_tool_designator_description, ObjectDesignatorDescription.Object)
            else self.cutting_tool_designator_description.resolve()
        )
        for pose, depth, axis in zip(self.cutting_poses, self.cutting_depths, self.cutting_axes):
            yield self.Action(
                obj_desig,
                tool_desig,
                pose,
                depth,
                axis,
            )