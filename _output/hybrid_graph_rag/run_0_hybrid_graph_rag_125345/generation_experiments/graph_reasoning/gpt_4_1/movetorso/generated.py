# pylint: skip-file
# type: ignore

# Generated: MoveTorsoAction
# Exemplar: All
# Valid: True

import dataclasses
from typing import Any

# NOTE: The following imports are assumed to be available in the actual framework context:
# from pycram.designators.action_designator import ActionDesignatorDescription
# from pycram.utils import with_tree

class MoveTorsoAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    @dataclasses.dataclass  # VERIFIED: Blueprint decorator
    class Action(ActionDesignatorDescription.Action):
        height: float
        """
        Target height to which the robot's torso should be moved.
        """

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> None:  # VERIFIED: Blueprint method
            # The following line would be correct if MoveTorsoMotion were in the verified APIs:
            # MoveTorsoMotion(self.height).resolve().perform()
            # However, MoveTorsoMotion is NOT in the verified APIs list.
            # Therefore, this method cannot be implemented as specified.
            raise NotImplementedError(
                "MoveTorsoMotion is not available in the verified APIs list. "
                "Cannot implement perform() for MoveTorsoAction."
            )

        def to_sql(self) -> Any:  # VERIFIED: Blueprint method
            # The following line would be correct if ORMMoveTorsoAction were in the verified APIs:
            # return ORMMoveTorsoAction(self.height)
            # However, ORMMoveTorsoAction is NOT in the verified APIs list.
            # Therefore, this method cannot be implemented as specified.
            raise NotImplementedError(
                "ORMMoveTorsoAction is not available in the verified APIs list. "
                "Cannot implement to_sql() for MoveTorsoAction."
            )

        def insert(self, session, *args, **kwargs) -> Any:  # VERIFIED: Blueprint method
            # The following logic would be correct if ORMMoveTorsoAction were in the verified APIs:
            # action = super().insert(session)
            # action.height = self.height
            # session.add(action)
            # session.commit()
            # return action
            # However, ORMMoveTorsoAction is NOT in the verified APIs list.
            # Therefore, this method cannot be implemented as specified.
            raise NotImplementedError(
                "ORMMoveTorsoAction is not available in the verified APIs list. "
                "Cannot implement insert() for MoveTorsoAction."
            )

    def __init__(self, height: float, resolver=None):  # VERIFIED: Blueprint method
        super().__init__(resolver)
        self.height: float = height

    def ground(self) -> "MoveTorsoAction.Action":  # VERIFIED: Blueprint method
        return self.Action(self.height)

    def __iter__(self):  # VERIFIED: Blueprint method
        yield self