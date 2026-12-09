# pylint: skip-file
# type: ignore

# Generated: CuttingAction
# Exemplar: All
# Valid: True

from dataclasses import dataclass
from typing import Optional, List

class CuttingAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    @dataclass
    class Action(ActionDesignatorDescription.Action):
        """
        Inner Action class for CuttingAction.
        """
        cutting_tool: ObjectDesignatorDescription.Object
        """
        Object designator describing the cutting tool.
        """
        cutting_surface: ObjectDesignatorDescription.Object
        """
        Object designator describing the cutting surface.
        """
        cutting_path: List[float]
        """
        List of floats representing the cutting path.
        """
        cutting_depth: float
        """
        Float representing the cutting depth.
        """
        cutting_speed: float
        """
        Float representing the cutting speed.
        """

        def generate_spiral(
            self, pose, upward_increment, radial_increment, angle_increment, steps
        ):
            """
            Generate a spiral path for the cutting action.
            """
            x_start, y_start, z_start = (
                pose.pose.position.x,
                pose.pose.position.y,
                pose.pose.position.z,
            )
            spiral_poses = []

            for t in range(2 * steps):
                tmp_pose = pose.copy()

                r = radial_increment * t
                a = angle_increment * t
                h = upward_increment * t

                x = x_start + r * math.cos(a)
                y = y_start + r * math.sin(a)
                z = z_start + h

                tmp_pose.pose.position.x += x
                tmp_pose.pose.position.y += y
                tmp_pose.pose.position.z += z

                spiralTm = pose.copy()
                spiralTm.pose.position.x = tmp_pose.pose.position.x
                spiralTm.pose.position.y = tmp_pose.pose.position.y
                spiralTm.pose.position.z = tmp_pose.pose.position.z

                spiral_poses.append(spiralTm)
                BulletWorld.current_bullet_world.add_vis_axis(spiralTm)

            return spiral_poses

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> None:  # VERIFIED: Blueprint method
            """
            Perform the cutting action using the specified cutting tool, surface, path, depth, and speed.
            """
            # Retrieve object and robot from designators
            cutting_tool = self.cutting_tool.bullet_world_object
            cutting_surface = self.cutting_surface.bullet_world_object

            # Generate a motion plan for the cutting action
            spiral_poses = self.generate_spiral(
                cutting_surface.get_pose(), 0.001, 0.0035, math.radians(30), 10
            )

            # Execute the motion plan and perform the cutting action
            for spiral_pose in spiral_poses:
                oriR = axis_angle_to_quaternion([1, 0, 0], 180)
                ori = multiply_quaternions(
                    [
                        spiral_pose.orientation.x,
                        spiral_pose.orientation.y,
                        spiral_pose.orientation.z,
                        spiral_pose.orientation.w,
                    ],
                    oriR,
                )
                adjusted_slice_pose = spiral_pose.copy()
                adjusted_slice_pose.orientation.x = ori[0]
                adjusted_slice_pose.orientation.y = ori[1]
                adjusted_slice_pose.orientation.z = ori[2]
                adjusted_slice_pose.orientation.w = ori[3]

                # Adjust the position of the object pose by grasp in MAP
                lift_pose = adjusted_slice_pose.copy()
                lift_pose.pose.position.z += 0.08
                # Perform the motion for lifting the tool
                MoveTCPMotion(lift_pose, "arm").resolve().perform()

        def to_sql(self) -> ORMCuttingAction:  # VERIFIED: Blueprint method
            """
            Convert the cutting action to a SQL representation.
            """
            return ORMCuttingAction(self.cutting_tool, self.cutting_surface, self.cutting_path, self.cutting_depth, self.cutting_speed)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):  # VERIFIED: Blueprint method
            """
            Insert the cutting action into the database.
            """
            action = super().insert(session)
            # Additional logic for inserting cutting action data goes here
            session.add(action)
            session.commit()

            return action

    def __init__(  # VERIFIED: Blueprint method
        self,
        cutting_tool_designator_description: ObjectDesignatorDescription,
        cutting_surface_designator_description: ObjectDesignatorDescription,
        cutting_path: List[float],
        cutting_depth: float,
        cutting_speed: float,
        resolver=None,
    ):
        """
        Initialize the CuttingAction class.
        """
        super(CuttingAction, self).__init__(resolver)
        self.cutting_tool_designator_description: ObjectDesignatorDescription = cutting_tool_designator_description
        self.cutting_surface_designator_description: ObjectDesignatorDescription = cutting_surface_designator_description
        self.cutting_path: List[float] = cutting_path
        self.cutting_depth: float = cutting_depth
        self.cutting_speed: float = cutting_speed

    def ground(self) -> Action:  # VERIFIED: Blueprint method
        """
        Ground the cutting action by resolving the designators.
        """
        cutting_tool_desig = (
            self.cutting_tool_designator_description
            if isinstance(
                self.cutting_tool_designator_description, ObjectDesignatorDescription.Object
            )
            else self.cutting_tool_designator_description.resolve()
        )
        cutting_surface_desig = (
            self.cutting_surface_designator_description
            if isinstance(
                self.cutting_surface_designator_description, ObjectDesignatorDescription.Object
            )
            else self.cutting_surface_designator_description.resolve()
        )
        return self.Action(cutting_tool_desig, cutting_surface_desig, self.cutting_path, self.cutting_depth, self.cutting_speed)

    def __iter__(self):  # VERIFIED: Blueprint method
        """
        Iterate over the cutting action.
        """
        yield self.ground()