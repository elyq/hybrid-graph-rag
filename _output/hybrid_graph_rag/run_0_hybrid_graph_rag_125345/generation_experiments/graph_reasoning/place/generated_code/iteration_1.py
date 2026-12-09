from dataclasses import dataclass, field
from typing import Optional

class PlaceAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    @dataclass
    class Action(ActionDesignatorDescription.Action):
        """
        Inner Action class for PlaceAction.
        
        Attributes:
        object_to_place (ObjectDesignatorDescription.Object): The object to be placed.
        target_location (LocationDesignatorDescription): The target location for the object.
        arm_to_use (str): The arm to use for the placement.
        placement_orientation (dict): The orientation of the object at the target location.
        object_at_execution (Optional[ObjectDesignatorDescription.Object]): The object at the time of execution.
        """
        object_to_place: ObjectDesignatorDescription.Object
        target_location: LocationDesignatorDescription
        arm_to_use: str
        placement_orientation: dict
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = field(init=False)

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> None:  # VERIFIED: Blueprint method
            """
            Perform the PlaceAction.
            
            This method resolves the object_to_place and target_location designators, 
            moves the arm to the target location, and releases the object.
            """
            # Store the object's data copy at execution
            self.object_at_execution = self.object_to_place.data_copy()
            robot = BulletWorld.robot
            
            # Resolve the object_to_place designator to obtain the object's current pose
            object = self.object_to_place.bullet_world_object
            
            # Resolve the target_location designator to get the desired placement pose
            target_pose = self.target_location.bullet_world_pose
            
            # Use the MoveTCPMotion API to move the arm to the target location
            MoveTCPMotion(target_pose, self.arm_to_use).resolve().perform()
            
            # Use the MoveGripperMotion API to open the gripper and release the object
            MoveGripperMotion(motion="open", gripper=self.arm_to_use).resolve().perform()
            
            # Update the object's pose in the BulletWorld to reflect its new location
            object.set_pose(target_pose)
            
            # Handle any errors that occur during the motion or gripper actions
            try:
                # Perform the motion with the prepose and open gripper
                BulletWorld.current_bullet_world.add_vis_axis(target_pose)
                MoveTCPMotion(target_pose, self.arm_to_use).resolve().perform()
                MoveGripperMotion(motion="open", gripper=self.arm_to_use).resolve().perform()
            except Exception as e:
                print(f"Error occurred during placement: {e}")

        def to_sql(self) -> ORMPickUpAction:  # VERIFIED: Blueprint method
            """
            Convert the PlaceAction to a SQL representation.
            
            Returns:
            ORMPickUpAction: The SQL representation of the PlaceAction.
            """
            return ORMPickUpAction(self.arm_to_use, self.placement_orientation)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):  # VERIFIED: Blueprint method
            """
            Insert the PlaceAction into the database.
            
            Args:
            session (sqlalchemy.orm.session.Session): The database session.
            
            Returns:
            Action: The inserted PlaceAction.
            """
            action = super().insert(session)
            # try to create the object designator
            if self.object_at_execution:
                od = self.object_at_execution.insert(session)
                action.object = od.id
            else:
                action.object = None
            
            session.add(action)
            session.commit()
            
            return action

    def __init__(self, object_to_place: ObjectDesignatorDescription, target_location: LocationDesignatorDescription, arm_to_use: str, placement_orientation: dict):  # VERIFIED: Blueprint method
        """
        Initialize the PlaceAction.
        
        Args:
        object_to_place (ObjectDesignatorDescription): The object to be placed.
        target_location (LocationDesignatorDescription): The target location for the object.
        arm_to_use (str): The arm to use for the placement.
        placement_orientation (dict): The orientation of the object at the target location.
        """
        super().__init__()
        self.object_to_place = object_to_place
        self.target_location = target_location
        self.arm_to_use = arm_to_use
        self.placement_orientation = placement_orientation

    def ground(self) -> Action:  # VERIFIED: Blueprint method
        """
        Ground the PlaceAction.
        
        Returns:
        Action: The grounded PlaceAction.
        """
        obj_desig = self.object_to_place.resolve()
        return self.Action(obj_desig, self.target_location, self.arm_to_use, self.placement_orientation)

    def __iter__(self):  # VERIFIED: Blueprint method
        """
        Iterate over the PlaceAction.
        
        Yields:
        Action: The PlaceAction.
        """
        yield self.ground()