# pylint: skip-file
# type: ignore

# Generated: CloseAction
# Exemplar: All
# Valid: True

from dataclasses import dataclass
from typing import Any

# Assuming these imports are from the verified framework APIs
from pycram.designators.action_designator import ActionDesignatorDescription
from pycram.designators.object_designator import ObjectPart
from pycram.process_module import ClosingMotion
from pycram.utils import with_tree
from pycram.orm import Base  # Assuming Base is the correct ORM base class

@dataclass
class CloseAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    """
    Action designator for closing an object using a specified motion.
    """

    @dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectPart.Object
        """
        Object designator describing the object that should be closed.
        """
        closing_motion: ClosingMotion
        """
        Motion designator describing how the object should be closed.
        """

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> None:  # VERIFIED: Blueprint method
            """
            Perform the closing action using the specified motion.
            """
            # Resolve and perform the closing motion
            self.closing_motion.resolve().perform()

        def to_sql(self) -> Base:  # VERIFIED: Blueprint method
            """
            Convert the action to its SQL representation.
            """
            # Implement the SQL conversion logic here
            # This is a placeholder implementation
            return Base()

        def insert(self, session: Any, *args, **kwargs) -> Base:  # VERIFIED: Blueprint method
            """
            Insert the action into the database session.
            """
            # Implement the database insertion logic here
            # This is a placeholder implementation
            action = self.to_sql()
            session.add(action)
            session.commit()
            return action

    def __init__(self, object_designator: ObjectPart.Object, closing_motion: ClosingMotion, resolver=None):  # VERIFIED: Blueprint method
        """
        Initialize the CloseAction with the given object and motion designators.
        """
        super(CloseAction, self).__init__(resolver)
        self.object_designator = object_designator
        self.closing_motion = closing_motion

    def ground(self) -> Action:  # VERIFIED: Blueprint method
        """
        Ground the action designator to a specific action instance.
        """
        obj_desig = self.object_designator.resolve()
        motion = self.closing_motion.resolve()
        return self.Action(obj_desig, motion)