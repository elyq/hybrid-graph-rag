# pylint: skip-file
# type: ignore

# Generated: DetectAction
# Exemplar: All
# Valid: True

import dataclasses
from typing import Iterator, Any

# Assume ActionDesignatorDescription, with_tree, and Base are available from the framework's core
# as they are part of the structural blueprint and reference implementation.

@dataclasses.dataclass  # VERIFIED: Blueprint decorator
class DetectAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    @dataclasses.dataclass  # VERIFIED: Blueprint decorator
    class Action(ActionDesignatorDescription.Action):
        detection_motion: "DetectingMotion"
        """
        Motion designator describing how the detection should be performed.
        """

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> None:  # VERIFIED: Blueprint method
            """
            Resolve the detection_motion designator and perform the detection motion.
            """
            motion_instance = self.detection_motion.resolve()
            motion_instance.perform()

        def to_sql(self) -> Any:  # VERIFIED: Blueprint method
            """
            Convert this action to its SQL (ORM) representation.
            Not implemented for DetectAction.
            """
            raise NotImplementedError()

        def insert(self, session, *args, **kwargs) -> Any:  # VERIFIED: Blueprint method
            """
            Insert this action into the database.
            Not implemented for DetectAction.
            """
            raise NotImplementedError()

    def __init__(self, detection_motion: "DetectingMotion", resolver=None):  # VERIFIED: Blueprint method
        super().__init__(resolver)
        self.detection_motion = detection_motion

    def ground(self) -> "DetectAction.Action":  # VERIFIED: Blueprint method
        """
        Ground the DetectAction by resolving the detection_motion designator.
        """
        motion_instance = (
            self.detection_motion
            if isinstance(self.detection_motion, DetectingMotion)
            else self.detection_motion.resolve()
        )
        return self.Action(motion_instance)

    def __iter__(self) -> Iterator["DetectAction.Action"]:  # VERIFIED: Blueprint method
        """
        Iterator over grounded actions (yields a single grounded action).
        """
        yield self.ground()