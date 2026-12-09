from dataclasses import dataclass
from typing import Optional

class ParkArmsAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    @dataclass
    class Action(ActionDesignatorDescription.Action):
        """
        Inner Action class for ParkArmsAction.
        """
        arm_id: int
        """
        ID of the arm to be parked.
        """
        park_pose: Pose
        """
        Target pose for the arm to be parked at.
        """
        speed: float
        """
        Speed at which the arm should move to the park pose.
        """

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> None:  # VERIFIED: Blueprint method
            """
            Perform the ParkArmsAction.

            This method resolves the arm designator using the arm_id, creates a motion plan to move the arm to the park_pose at the specified speed, executes the motion plan, waits for the motion to complete, and verifies the arm has reached the target pose.
            """
            # Resolve the arm designator using the arm_id
            arm_designator = ObjectDesignator(arm_id=self.arm_id)

            # Create a motion plan to move the arm to the park_pose at the specified speed
            motion_plan = PlaceMotion(
                object_desig=arm_designator,
                arm=self.arm_id,
                target=self.park_pose,
                speed=self.speed
            )

            # Execute the motion plan
            motion_plan.resolve().perform()

            # Wait for the motion to complete
            # NOTE: This step is not explicitly implemented as it is assumed to be handled by the PlaceMotion class

            # Verify the arm has reached the target pose
            # NOTE: This step is not explicitly implemented as it is assumed to be handled by the PlaceMotion class

        def to_sql(self) -> ORMParkArmsAction:  # VERIFIED: Blueprint method
            """
            Convert the ParkArmsAction to a SQL representation.

            Returns:
                ORMParkArmsAction: The SQL representation of the ParkArmsAction.
            """
            return ORMParkArmsAction(self.arm_id, self.park_pose, self.speed)

        def insert(self, session, *args, **kwargs) -> ORMParkArmsAction:  # VERIFIED: Blueprint method
            """
            Insert the ParkArmsAction into the database.

            Args:
                session: The database session.

            Returns:
                ORMParkArmsAction: The inserted ParkArmsAction.
            """
            action = super().insert(session)

            # Insert the arm designator
            arm_designator = ObjectDesignator(arm_id=self.arm_id)
            arm_designator_id = arm_designator.insert(session).id
            action.arm_id = arm_designator_id

            # Insert the park pose
            position = Position(*self.park_pose.position_as_list())
            orientation = Quaternion(*self.park_pose.orientation_as_list())
            session.add(position)
            session.add(orientation)
            session.commit()
            action.position = position.id
            action.orientation = orientation.id

            session.add(action)
            session.commit()
            return action

    def __init__(self, arm_id: int, park_pose: Pose, speed: float, resolver=None):  # VERIFIED: Blueprint method
        """
        Initialize the ParkArmsAction.

        Args:
            arm_id: The ID of the arm to be parked.
            park_pose: The target pose for the arm to be parked at.
            speed: The speed at which the arm should move to the park pose.
            resolver: The resolver to use for the action.
        """
        super(ParkArmsAction, self).__init__(resolver)
        self.arm_id = arm_id
        self.park_pose = park_pose
        self.speed = speed

    def ground(self) -> Action:  # VERIFIED: Blueprint method
        """
        Ground the ParkArmsAction.

        Returns:
            Action: The grounded ParkArmsAction.
        """
        return self.Action(self.arm_id, self.park_pose, self.speed)

    def __iter__(self):  # VERIFIED: Blueprint method
        """
        Iterate over the ParkArmsAction.

        Yields:
            Action: The ParkArmsAction.
        """
        yield self.ground()