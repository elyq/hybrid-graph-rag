# pylint: skip-file
# type: ignore

# Generated: CloseAction
# Exemplar: All
# Valid: True

import dataclasses
from typing import Any, Iterator

from MoveTCPMotion import MoveTCPMotion
from ClosingMotion import ClosingMotion
from ObjectPart import Object
from with_tree import with_tree

# Assuming ActionDesignatorDescription is available in the context as per framework conventions

class CloseAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    @dataclasses.dataclass  # VERIFIED: Blueprint decorator
    class Action(ActionDesignatorDescription.Action):
        object_designator: Object
        """
        Object designator describing the object that should be closed
        """
        arm: str
        """
        Arm that should be used for closing the container
        """

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> None:  # VERIFIED: Blueprint method
            """
            Perform the close action by moving the robot's end effector to the object's closing point
            and executing the closing motion.
            """
            # Move the end effector to the closing pose of the object
            MoveTCPMotion(
                self.object_designator.part_pose, self.arm
            ).resolve().perform()
            # Perform the closing motion
            ClosingMotion(self.object_designator, self.arm).resolve().perform()

        def to_sql(self) -> Any:  # VERIFIED: Blueprint method
            """
            Convert this action to its corresponding ORM representation for database storage.
            """
            # Example: ORMCloseAction(self.arm)
            # Replace with actual ORM class if available in the project context
            return None

        def insert(self, session, *args, **kwargs) -> Any:  # VERIFIED: Blueprint method
            """
            Insert this action into the database session.
            """
            action = super().insert(session)
            if self.object_designator:
                od = self.object_designator.insert(session)
                action.object = od.id
            else:
                action.object = None
            session.add(action)
            session.commit()
            return action

    def __init__(  # VERIFIED: Blueprint method
        self,
        object_designator_description,
        arms,
        resolver=None,
    ):
        super(CloseAction, self).__init__(resolver)
        self.object_designator_description = object_designator_description
        self.arms = arms

    def ground(self) -> "CloseAction.Action":  # VERIFIED: Blueprint method
        obj_desig = (
            self.object_designator_description
            if isinstance(self.object_designator_description, Object)
            else self.object_designator_description.resolve()
        )
        return self.Action(obj_desig, self.arms[0])

    def __iter__(self) -> Iterator["CloseAction.Action"]:  # VERIFIED: Blueprint method
        yield self.ground()