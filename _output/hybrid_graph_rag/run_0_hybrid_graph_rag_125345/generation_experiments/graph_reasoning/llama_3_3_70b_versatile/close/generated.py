# pylint: skip-file
# type: ignore

# Generated: CloseAction
# Exemplar: All
# Valid: True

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
            self.closing_motion.resolve().perform()
            ClosingMotion(self.object_to_close, self.closing_motion).resolve().perform()

        def to_sql(self) -> Base:  # VERIFIED: Blueprint method
            """
            Convert the action to a SQL representation.
            
            This method returns a Base object representing the action in the database.
            """
            return Base()

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:  # VERIFIED: Blueprint method
            """
            Insert the action into the database.
            
            This method inserts the action into the database and returns the inserted object.
            """
            action = super().insert(session)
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
        return self.Action(self.object_to_close, self.closing_motion)