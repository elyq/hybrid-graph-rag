from dataclasses import dataclass
from typing import Optional

@dataclass
class PickUpAction(ActionDesignatorDescription.Action):  # HIGH: Framework pattern
    """
    Inner Action class for PickUpAction.
    
    Attributes:
    object_to_pick_up (ObjectDesignatorDescription.Object): Object designator describing the object to pick up.
    gripper_pose (Pose): Pose of the gripper.
    pick_up_height (float): Height at which the object should be picked up.
    """
    object_to_pick_up: ObjectDesignatorDescription.Object
    gripper_pose: Pose
    pick_up_height: float

    @with_tree  # VERIFIED: Blueprint decorator
    def perform(self) -> None:  # VERIFIED: Blueprint method
        """
        Perform the pick up action.
        
        This method moves the gripper to the pick up height, opens the gripper, moves the gripper to the object,
        closes the gripper, lifts the object, and inserts the pick up action into the database.
        """
        # Move the gripper to the pick up height
        MoveTCPMotion(Pose(self.gripper_pose.position_as_list(), self.gripper_pose.orientation_as_list())).perform()
        
        # Open the gripper
        OpeningMotion().perform()
        
        # Move the gripper to the object
        MoveTCPMotion(Pose(self.object_to_pick_up.position_as_list(), self.object_to_pick_up.orientation_as_list())).perform()
        
        # Close the gripper
        ClosingMotion().perform()
        
        # Lift the object
        MoveTCPMotion(Pose(self.gripper_pose.position_as_list(), self.gripper_pose.orientation_as_list())).perform()
        
        # Insert the pick up action into the database
        self.to_sql().insert()

    def to_sql(self) -> ORMPickUpAction:  # VERIFIED: Blueprint method
        """
        Convert the pick up action to a SQL object.
        
        Returns:
        ORMPickUpAction: The SQL object representing the pick up action.
        """
        return ORMPickUpAction(self.object_to_pick_up, self.gripper_pose, self.pick_up_height)

    def insert(self, session, *args, **kwargs) -> ORMPickUpAction:  # VERIFIED: Blueprint method
        """
        Insert the pick up action into the database.
        
        Args:
        session: The database session.
        
        Returns:
        ORMPickUpAction: The inserted pick up action.
        """
        action = super().insert(session)
        
        if self.object_to_pick_up:
            od = self.object_to_pick_up.insert(session)
            action.object = od.id
        else:
            action.object = None
        
        if self.gripper_pose:
            position = Position(*self.gripper_pose.position_as_list())
            orientation = Quaternion(*self.gripper_pose.orientation_as_list())
            session.add(position)
            session.add(orientation)
            session.commit()
            action.position = position.id
            action.orientation = orientation.id
        else:
            action.position = None
            action.orientation = None
        
        session.add(action)
        session.commit()
        return action

    def __init__(self, object_to_pick_up: ObjectDesignatorDescription.Object, gripper_pose: Pose, pick_up_height: float):  # VERIFIED: Blueprint method
        """
        Initialize the PickUpAction.
        
        Args:
        object_to_pick_up (ObjectDesignatorDescription.Object): Object designator describing the object to pick up.
        gripper_pose (Pose): Pose of the gripper.
        pick_up_height (float): Height at which the object should be picked up.
        """
        super().__init__()
        self.object_to_pick_up = object_to_pick_up
        self.gripper_pose = gripper_pose
        self.pick_up_height = pick_up_height

class PickUpActionDesignator(ActionDesignatorDescription):
    def __init__(self, object_to_pick_up: ObjectDesignatorDescription.Object, gripper_pose: Pose, pick_up_height: float):  # VERIFIED: Blueprint method
        """
        Initialize the PickUpActionDesignator.
        
        Args:
        object_to_pick_up (ObjectDesignatorDescription.Object): Object designator describing the object to pick up.
        gripper_pose (Pose): Pose of the gripper.
        pick_up_height (float): Height at which the object should be picked up.
        """
        super().__init__()
        self.object_to_pick_up = object_to_pick_up
        self.gripper_pose = gripper_pose
        self.pick_up_height = pick_up_height

    def ground(self) -> Action:  # VERIFIED: Blueprint method
        """
        Ground the pick up action.
        
        Returns:
        Action: The grounded pick up action.
        """
        obj_desig = (
            self.object_to_pick_up
            if isinstance(self.object_to_pick_up, ObjectDesignatorDescription.Object)
            else self.object_to_pick_up.resolve()
        )
        return PickUpAction(obj_desig, self.gripper_pose, self.pick_up_height)