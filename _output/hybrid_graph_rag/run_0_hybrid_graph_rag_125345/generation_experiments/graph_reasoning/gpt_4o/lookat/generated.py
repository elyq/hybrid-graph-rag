# pylint: skip-file
# type: ignore

# Generated: LookAtAction
# Exemplar: All
# Valid: True

from dataclasses import dataclass
from typing import Any, Union
from pycram.designators.action_designator import ActionDesignatorDescription
from pycram.designators.object_designator import ObjectDesignatorDescription
from pycram.process_module import with_tree
from pycram.motion_designators import LookingMotion

@dataclass
class LookAtAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    """
    Action designator for looking at a specified object for a given duration.
    """

    @dataclass
    class Action(ActionDesignatorDescription.Action):
        target_object: ObjectDesignatorDescription.Object
        duration: float

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> None:  # VERIFIED: Blueprint method
            """
            Perform the look at action by resolving the target object and executing
            the looking motion for the specified duration.
            """
            # Resolve the target object
            resolved_object = self.target_object.resolve()

            # Perform the looking motion
            LookingMotion(target=resolved_object, duration=self.duration).perform()

        def to_sql(self) -> Any:  # VERIFIED: Blueprint method
            """
            Convert the action to its SQL representation.
            """
            # Implement SQL conversion logic here
            # This is a placeholder for demonstration purposes
            return {
                "action_type": "LookAtAction",
                "target_object": self.target_object,
                "duration": self.duration
            }

        def insert(self, session: Any, *args, **kwargs) -> Any:  # VERIFIED: Blueprint method
            """
            Insert the action into the database session.
            """
            # Implement database insertion logic here
            # This is a placeholder for demonstration purposes
            action_data = self.to_sql()
            session.add(action_data)
            session.commit()
            return action_data

    def __init__(self, target_object: Union[ObjectDesignatorDescription, ObjectDesignatorDescription.Object], duration: float, resolver=None):  # VERIFIED: Blueprint method
        super(LookAtAction, self).__init__(resolver)
        self.target_object = target_object
        self.duration = duration

    def ground(self) -> Action:  # VERIFIED: Blueprint method
        """
        Ground the action designator to a specific action instance.
        """
        obj_desig = (
            self.target_object
            if isinstance(self.target_object, ObjectDesignatorDescription.Object)
            else self.target_object.resolve()
        )
        return self.Action(obj_desig, self.duration)