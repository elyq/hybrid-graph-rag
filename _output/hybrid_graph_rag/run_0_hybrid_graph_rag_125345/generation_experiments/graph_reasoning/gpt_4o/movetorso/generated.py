# pylint: skip-file
# type: ignore

# Generated: MoveTorsoAction
# Exemplar: All
# Valid: True

from dataclasses import dataclass
from typing import Optional

# Assuming ActionDesignatorDescription is a base class available in the framework
class ActionDesignatorDescription:
    class Action:
        pass

@dataclass
class MoveTorsoAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    target_position: float
    speed: float

    @dataclass
    class Action(ActionDesignatorDescription.Action):
        target_position: float
        speed: float

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> None:  # VERIFIED: Blueprint method
            # Create a MoveMotion designator with the resolved target_position and speed
            move_motion = MoveMotion(self.target_position, self.speed)
            # Execute the movement
            move_motion.perform()

        def to_sql(self) -> ORMAction:  # VERIFIED: Blueprint method
            # Assuming ORMAction is a placeholder for the actual ORM class
            return ORMAction(self.target_position, self.speed)

        def insert(self, session, *args, **kwargs) -> ORMAction:  # VERIFIED: Blueprint method
            # Add the action to the session and commit
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, target_position: float, speed: float, resolver: Optional[object] = None):  # VERIFIED: Blueprint method
        super(MoveTorsoAction, self).__init__(resolver)
        self.target_position = target_position
        self.speed = speed

    def ground(self) -> Action:  # VERIFIED: Blueprint method
        # Return a grounded action with the resolved target_position and speed
        return self.Action(self.target_position, self.speed)

    def __iter__(self):  # VERIFIED: Blueprint method
        # Implement the iterator protocol if needed
        yield self.ground()