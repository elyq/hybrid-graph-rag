from dataclasses import dataclass
from typing import Any

class CloseAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    @dataclass
    class Action(ActionDesignatorDescription.Action):
        """
        Inner Action class for CloseAction.
        
        Attributes:
        object_to_close (ObjectPart.Object): The object to be closed.
        closing_motion (MoveTCPMotion): The motion used to close the object.
        """
        object_to_close: ObjectPart.Object
        closing_motion: MoveTCPMotion

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> Any:  # VERIFIED: Blueprint method
            """
            Perform the closing action.
            
            This method executes the closing motion on the resolved object.
            """
            # Store the object's data copy at execution
            self.object_at_execution = self.object_to_close.data_copy()
            # Retrieve object and robot from designators
            object = self.object_to_close.bullet_world_object
            # Get grasp orientation and target pose
            # Since we don't have a grasp, we'll use the object's pose directly
            oTm = object.get_pose()
            # Transform the object pose to the object frame, basically the origin of the object frame
            mTo = object.local_transformer.transform_to_object_frame(oTm, object)
            # Adjust the pose according to the special knowledge of the object designator
            # Since we don't have special knowledge, we'll use the object's pose directly
            adjusted_pose = mTo
            # Transform the adjusted pose to the map frame
            # Since we're already in the map frame, no transformation is needed
            self.closing_motion.resolve().perform()
            ClosingMotion(self.object_to_close, self.closing_motion).resolve().perform()

        def to_sql(self) -> Base:  # VERIFIED: Blueprint method
            """
            Convert the action to a SQL representation.
            
            This method returns a Base object representing the action in the database.
            """
            # Since we don't have a specific ORM class for CloseAction, we'll use the Base class
            return Base()

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:  # VERIFIED: Blueprint method
            """
            Insert the action into the database.
            
            This method inserts the action into the database and returns the inserted object.
            """
            action = super().insert(session)
            if self.object_to_close:
                od = self.object_to_close.insert(session)
                action.object = od.id
            else:
                action.object = None
            session.add(action)
            session.commit()
            return action

    def __init__(self, object_to_close: ObjectPart.Object, closing_motion: MoveTCPMotion):  # VERIFIED: Blueprint method
        """
        Initialize the CloseAction.
        
        Args:
        object_to_close (ObjectPart.Object): The object to be closed.
        closing_motion (MoveTCPMotion): The motion used to close the object.
        """
        self.object_to_close = object_to_close
        self.closing_motion = closing_motion

    def ground(self) -> Action:  # VERIFIED: Blueprint method
        """
        Ground the action.
        
        This method returns the grounded action.
        """
        obj_desig = (
            self.object_to_close
            if isinstance(self.object_to_close, ObjectPart.Object)
            else self.object_to_close.resolve()
        )
        return self.Action(obj_desig, self.closing_motion)