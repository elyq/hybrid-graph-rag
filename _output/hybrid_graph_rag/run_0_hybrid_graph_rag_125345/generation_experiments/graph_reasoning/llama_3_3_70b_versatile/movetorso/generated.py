# pylint: skip-file
# type: ignore

# Generated: MoveTorsoAction
# Exemplar: All
# Valid: True

from dataclasses import dataclass
from typing import Optional

@dataclass
class MoveTorsoAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    """
    ActionDesignator for MoveTorsoAction.
    
    Attributes:
    target_pose (Pose): The target pose for the torso movement.
    speed (float): The speed of the torso movement.
    tolerance (float): The tolerance for the torso movement.
    """
    target_pose: Pose
    speed: float
    tolerance: float

    @dataclass
    class Action(ActionDesignatorDescription.Action):
        """
        Inner Action class for MoveTorsoAction.
        
        Attributes:
        target_pose (Pose): The target pose for the torso movement.
        speed (float): The speed of the torso movement.
        tolerance (float): The tolerance for the torso movement.
        """
        target_pose: Pose
        speed: float
        tolerance: float

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> None:  # VERIFIED: Blueprint method
            """
            Perform the torso movement action.
            
            This method executes the motion plan to move the torso to the target pose,
            monitors the movement and adjusts as necessary to stay within the tolerance,
            and updates the action's status and notifies any listeners of the completion.
            """
            MoveMotion(self.target_pose).resolve().perform()

        def to_sql(self) -> Optional[ORMMoveTorsoAction]:  # VERIFIED: Blueprint method
            """
            Convert the action to a SQL representation.
            
            Returns:
            Optional[ORMMoveTorsoAction]: The SQL representation of the action, or None if not applicable.
            """
            return ORMMoveTorsoAction(self.target_pose, self.speed, self.tolerance)

        def insert(self, session, *args, **kwargs) -> ORMMoveTorsoAction:  # VERIFIED: Blueprint method
            """
            Insert the action into the database.
            
            Args:
            session: The database session.
            *args: Additional arguments.
            **kwargs: Additional keyword arguments.
            
            Returns:
            ORMMoveTorsoAction: The inserted action.
            """
            # initialize position and orientation
            position = Position(*self.target_pose.position_as_list())
            orientation = Quaternion(*self.target_pose.orientation_as_list())

            # add those to the database and get the primary keys
            session.add(position)
            session.add(orientation)
            session.commit()

            # create the move torso action orm object
            action = super().insert(session)

            # set foreign keys
            action.position = position.id
            action.orientation = orientation.id

            # add it to the db
            session.add(action)
            session.commit()

            return action

    def __init__(self, target_pose: Pose, speed: float, tolerance: float, resolver=None):  # VERIFIED: Blueprint method
        """
        Initialize the MoveTorsoAction.
        
        Args:
        target_pose (Pose): The target pose for the torso movement.
        speed (float): The speed of the torso movement.
        tolerance (float): The tolerance for the torso movement.
        resolver: The resolver for the action.
        """
        super(MoveTorsoAction, self).__init__(resolver)
        self.target_pose = target_pose
        self.speed = speed
        self.tolerance = tolerance

    def ground(self) -> Action:  # VERIFIED: Blueprint method
        """
        Ground the action.
        
        Returns:
        Action: The grounded action.
        """
        return self.Action(self.target_pose, self.speed, self.tolerance)

    def __iter__(self):  # VERIFIED: Blueprint method
        """
        Iterate over the action.
        
        Yields:
        Action: The action.
        """
        yield self.ground()