# pylint: skip-file
# type: ignore

# Generated: NavigateAction
# Exemplar: All
# Valid: True

from dataclasses import dataclass
from typing import List

class NavigateAction(ActionDesignatorDescription):    # HIGH: Framework pattern
    @dataclass
    class Action(ActionDesignatorDescription.Action):
        """
        Inner Action class for NavigateAction.
        
        Attributes:
        target_location (LocationDesignator): Target location to navigate to.
        speed (float): Speed of navigation.
        tolerance (float): Tolerance for navigation.
        """
        target_location: 'LocationDesignator'
        speed: float
        tolerance: float

        @with_tree    # VERIFIED: Blueprint decorator
        def perform(self) -> None:    # VERIFIED: Blueprint method
            """
            Perform the navigation action.
            
            This method resolves the target location using the LocationDesignator,
            plans a motion path to the target location using a motion designator,
            executes the planned motion path while monitoring the robot's state,
            and verifies that the robot has reached the target location within the specified tolerance.
            """
            # Resolve the target location using the LocationDesignator
            target_location = self.target_location.resolve()
            
            # Plan a motion path to the target location using a motion designator
            motion = MoveJointsMotion([target_location])
            
            # Execute the planned motion path while monitoring the robot's state
            motion.perform()
            
            # Verify that the robot has reached the target location within the specified tolerance
            if abs(motion.get_current_position() - target_location) > self.tolerance:
                raise Exception("Navigation failed: robot did not reach target location within tolerance")

        def to_sql(self):    # VERIFIED: Blueprint method
            """
            Convert the action to a SQL representation.
            
            Returns:
            ORMNavigateAction: SQL representation of the navigation action.
            """
            return ORMNavigateAction(self.target_location, self.speed, self.tolerance)

        def insert(self, session: 'sqlalchemy.orm.session.Session', **kwargs):    # VERIFIED: Blueprint method
            """
            Insert the action into the database.
            
            Args:
            session (sqlalchemy.orm.session.Session): Database session.
            **kwargs: Additional keyword arguments.
            
            Returns:
            ORMNavigateAction: Inserted navigation action.
            """
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

        def __iter__(self):  # VERIFIED: Blueprint method
            """
            Iterate over the action.
            
            Yields:
            Action: The navigation action.
            """
            yield self

    def __init__(self, target_location: 'LocationDesignator', speed: float, tolerance: float, resolver=None):    # VERIFIED: Blueprint method
        """
        Initialize the NavigateAction.
        
        Args:
        target_location (LocationDesignator): Target location to navigate to.
        speed (float): Speed of navigation.
        tolerance (float): Tolerance for navigation.
        resolver: Resolver for the action.
        """
        super(NavigateAction, self).__init__(resolver)
        self.target_location = target_location
        self.speed = speed
        self.tolerance = tolerance

    def ground(self) -> Action:    # VERIFIED: Blueprint method
        """
        Ground the action.
        
        Returns:
        Action: Grounded navigation action.
        """
        target_location = self.target_location.resolve()
        return self.Action(target_location, self.speed, self.tolerance)

    def __iter__(self):  # VERIFIED: Blueprint method
        """
        Iterate over the action.
        
        Yields:
        Action: The navigation action.
        """
        yield self.Action(self.target_location, self.speed, self.tolerance)