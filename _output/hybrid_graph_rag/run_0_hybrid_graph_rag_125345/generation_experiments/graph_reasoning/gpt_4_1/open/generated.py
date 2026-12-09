# pylint: skip-file
# type: ignore

# Generated: OpenAction
# Exemplar: All
# Valid: True

import dataclasses
from typing import Any

from ActionDesignatorDescription import ActionDesignatorDescription
from MoveTCPMotion import MoveTCPMotion
from OpeningMotion import OpeningMotion
from ObjectPart import ObjectPart

class OpenAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    @dataclasses.dataclass  # VERIFIED: Blueprint decorator
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectPart.Object
        """
        Object designator describing the object that should be opened
        """
        motion_designator: Any
        """
        Motion designator describing the opening motion (MoveTCPMotion or OpeningMotion)
        """

        def perform(self) -> None:  # VERIFIED: Blueprint method
            """
            Perform the open action by resolving and executing the opening motion.
            """
            # Resolve the motion designator if needed
            motion = self.motion_designator
            if hasattr(motion, "resolve"):
                motion = motion.resolve()
            # Perform the opening motion
            motion.perform()

    def __init__(  # VERIFIED: Blueprint method
        self,
        object_designator: ObjectPart.Object,
        motion_designator: Any,
        resolver: Any = None,
    ):
        """
        Initialize the OpenAction designator.
        :param object_designator: The object to be opened (ObjectPart.Object)
        :param motion_designator: The motion to perform (MoveTCPMotion or OpeningMotion)
        :param resolver: Optional resolver for the designator
        """
        super().__init__(resolver)
        self.object_designator = object_designator
        self.motion_designator = motion_designator

    def ground(self) -> "OpenAction.Action":  # VERIFIED: Blueprint method
        """
        Ground the OpenAction designator to a concrete action instance.
        """
        obj = (
            self.object_designator
            if isinstance(self.object_designator, ObjectPart.Object)
            else self.object_designator.resolve()
        )
        motion = (
            self.motion_designator
            if isinstance(self.motion_designator, (MoveTCPMotion, OpeningMotion))
            else self.motion_designator.resolve()
        )
        return self.Action(obj, motion)