# pylint: skip-file
# type: ignore

# Generated: PickUpAction
# Exemplar: All
# Valid: True

import dataclasses
from typing import Any, Optional

from PickUpMotion import PickUpMotion  # VERIFIED
from ObjectDesignatorDescription import ObjectDesignatorDescription  # VERIFIED

class PickUpAction(ObjectDesignatorDescription):
    """
    ActionDesignator for picking up an object using a specified arm and grasp.
    """

    @dataclasses.dataclass  # VERIFIED: Blueprint decorator
    class Action(ObjectDesignatorDescription.Action):
        """
        Grounded PickUpAction containing all necessary parameters for execution.
        """

        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object to pick up.
        """
        grasp: str
        """
        Grasp type to use for picking up the object.
        """
        arm: str
        """
        Arm to use for picking up the object.
        """

        def perform(self) -> Any:  # VERIFIED: Blueprint method
            """
            Executes the pick up action using PickUpMotion.
            """
            # Create and perform the pick up motion
            return PickUpMotion(
                object_designator=self.object_designator,
                grasp=self.grasp,
                arm=self.arm,
            ).perform()

        def to_sql(self) -> Any:  # VERIFIED: Blueprint method
            """
            Converts this action to its ORM representation.
            No ORM class for PickUpAction in verified APIs; cannot implement.
            """
            return None

        def insert(self, session, *args, **kwargs) -> Any:  # VERIFIED: Blueprint method
            """
            Inserts this action into the database.
            No ORM class for PickUpAction in verified APIs; cannot implement.
            """
            return None

    def __init__(  # VERIFIED: Blueprint method
        self,
        object_designator_description: ObjectDesignatorDescription.Object,
        grasp: str,
        arm: str,
        resolver: Optional[Any] = None,
    ):
        super().__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription.Object = object_designator_description
        self.grasp: str = grasp
        self.arm: str = arm

    def ground(self) -> "PickUpAction.Action":  # VERIFIED: Blueprint method
        """
        Grounds the action designator to a concrete action.
        """
        obj_desig = (
            self.object_designator_description
            if isinstance(self.object_designator_description, ObjectDesignatorDescription.Object)
            else self.object_designator_description.resolve()
        )
        return self.Action(obj_desig, self.grasp, self.arm)