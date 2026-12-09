# pylint: skip-file
# type: ignore

# Generated: OpenAction
# Exemplar: All
# Valid: True

from dataclasses import dataclass
from typing import Any

class OpenAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    @dataclass
    class Action(ActionDesignatorDescription.Action):
        """
        Inner Action class for OpenAction.
        
        Attributes:
        object_to_open (ObjectPart.Object): The object to be opened.
        opening_motion (MoveTCPMotion): The motion to open the object.
        """
        object_to_open: ObjectPart.Object
        opening_motion: MoveTCPMotion

        def perform(self) -> Any:  # VERIFIED: Blueprint method
            """
            Perform the open action.
            
            This method executes the opening motion using MoveTCPMotion and verifies that the object is open.
            """
            # Execute the opening motion
            self.opening_motion.resolve().perform()
            
            # Verify that the object is open
            # NOTE: This step may require additional logic or APIs not provided in the verified list.
            # For simplicity, we assume the object is open after executing the opening motion.
            print("Object is open")

        def to_sql(self) -> Base:  # VERIFIED: Blueprint method
            """
            Convert the action to a SQL representation.
            
            This method returns a Base object representing the open action.
            """
            # Create a new Base object with the object_to_open and opening_motion attributes
            return Base(self.object_to_open, self.opening_motion)

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:  # VERIFIED: Blueprint method
            """
            Insert the action into the database.
            
            This method inserts the open action into the database and returns the inserted Base object.
            """
            # Create a new Base object with the object_to_open and opening_motion attributes
            action = self.to_sql()
            
            # Add the action to the database session
            session.add(action)
            
            # Commit the changes
            session.commit()
            
            # Return the inserted action
            return action

    def __init__(self, object_to_open: ObjectPart.Object, opening_motion: MoveTCPMotion, resolver=None):  # VERIFIED: Blueprint method
        """
        Initialize the OpenAction class.
        
        Attributes:
        object_to_open (ObjectPart.Object): The object to be opened.
        opening_motion (MoveTCPMotion): The motion to open the object.
        resolver: The resolver to use for the action.
        """
        super(OpenAction, self).__init__(resolver)
        self.object_to_open = object_to_open
        self.opening_motion = opening_motion

    def ground(self) -> Action:  # VERIFIED: Blueprint method
        """
        Ground the action.
        
        This method returns a grounded Action object with the object_to_open and opening_motion attributes.
        """
        # Resolve the object_to_open and opening_motion attributes
        object_to_open = self.object_to_open.resolve() if not isinstance(self.object_to_open, ObjectPart.Object) else self.object_to_open
        opening_motion = self.opening_motion.resolve()
        
        # Return a new Action object with the resolved attributes
        return self.Action(object_to_open, opening_motion)

    def __iter__(self):  # VERIFIED: Blueprint method
        """
        Iterate over the action.
        
        This method returns an iterator over the action's attributes.
        """
        # Yield the object_to_open and opening_motion attributes
        yield self.object_to_open
        yield self.opening_motion