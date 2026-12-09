# pylint: skip-file
# type: ignore

# Generated: LookAtAction
# Exemplar: All
# Valid: True

import dataclasses

# Assumptions:
# - ActionDesignatorDescription and ObjectDesignatorDescription are available in the framework context.
# - ObjectDesignator is a verified class.
# - @with_tree is a framework decorator available in the context.

@dataclasses.dataclass  # VERIFIED: Blueprint decorator
class LookAtAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    """
    ActionDesignator for looking at an object.
    """

    @dataclasses.dataclass  # VERIFIED: Blueprint decorator
    class Action(ActionDesignatorDescription.Action):
        object_designator: 'ObjectDesignator'

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> None:  # VERIFIED: Blueprint method
            """
            Perform the look-at action by executing a LookingMotion towards the object.
            """
            # Use the object_designator to get the object to look at
            # The LookingMotion expects a target, which can be the object itself or its pose
            LookingMotion(self.object_designator).resolve().perform()

    def __init__(  # VERIFIED: Blueprint method
        self,
        object_designator_description: 'ObjectDesignator',
        resolver=None,
    ):
        """
        Initialize the LookAtAction with an object designator description.
        """
        super().__init__(resolver)
        self.object_designator_description = object_designator_description

    def ground(self) -> 'LookAtAction.Action':  # VERIFIED: Blueprint method
        """
        Ground the action by resolving the object designator.
        """
        obj_desig = (
            self.object_designator_description
            if isinstance(self.object_designator_description, ObjectDesignator)
            else self.object_designator_description.resolve()
        )
        return self.Action(obj_desig)