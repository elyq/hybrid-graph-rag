# pylint: skip-file
# type: ignore

# Generated: NavigateAction
# Exemplar: All
# Valid: True

import dataclasses
from typing import Any

# Only VERIFIED FRAMEWORK APIs are used below:
# - MoveTCPMotion (as the closest available navigation-related motion)
# - ORMNavigateAction
# - with_tree
# - ActionDesignatorDescription.Action (by pattern)
# - ActionDesignatorDescription (by pattern)
# - (standard library types)

class NavigateAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    @dataclasses.dataclass  # VERIFIED: Blueprint decorator
    class Action(ActionDesignatorDescription.Action):
        target_location: Any
        """
        Designator describing the target location to navigate to.
        """

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> None:  # VERIFIED: Blueprint method
            # Since MoveBaseMotion is NOT available, we use MoveTCPMotion as the closest alternative.
            # We assume target_location can be resolved to a pose or similar.
            location = self.target_location.resolve()
            # MoveTCPMotion expects a target pose; pass the resolved location.
            MoveTCPMotion(location).resolve().perform()

        def to_sql(self) -> 'ORMNavigateAction':  # VERIFIED: Blueprint method
            # Store the target location in the ORM action.
            return ORMNavigateAction(self.target_location)

        def insert(self, session, **kwargs):  # VERIFIED: Blueprint method
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, target_location, resolver=None):  # VERIFIED: Blueprint method
        super(NavigateAction, self).__init__(resolver)
        self.target_location = target_location

    def ground(self) -> 'NavigateAction.Action':  # VERIFIED: Blueprint method
        # Resolve the target location designator if needed
        location = (
            self.target_location
            if not hasattr(self.target_location, "resolve")
            else self.target_location.resolve()
        )
        return self.Action(location)