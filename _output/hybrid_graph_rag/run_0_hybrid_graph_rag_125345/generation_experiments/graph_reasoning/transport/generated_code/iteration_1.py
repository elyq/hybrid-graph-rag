from dataclasses import dataclass
from typing import List, Union

class TransportAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    @dataclass
    class Action(ActionDesignatorDescription.Action):
        """
        Inner Action class for TransportAction.
        
        Attributes:
        object_to_transport (ObjectDesignatorDescription.Object): Object designator describing the object to be transported.
        source_location (Pose): Source location of the object.
        destination_location (Pose): Destination location of the object.
        """
        object_to_transport: ObjectDesignatorDescription.Object
        source_location: Pose
        destination_location: Pose

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> None:  # VERIFIED: Blueprint method
            """
            Perform the transport action.
            
            This method plans a motion to move the object from the source location to the destination location,
            executes the planned motion, and updates the action's status and logs any relevant information.
            """
            # Plan a motion to move the object from the source location to the destination location
            motion = TransportMotion(
                object_desig=self.object_to_transport,
                source=self.source_location,
                destination=self.destination_location,
            )
            # Execute the planned motion
            motion.resolve().perform()
            # Update the action's status and log any relevant information
            # NOTE: This part is not implemented as it requires additional APIs not in the verified list

        def to_sql(self) -> ORMPickUpAction:  # VERIFIED: Blueprint method
            """
            Convert the action to a SQL representation.
            
            Returns:
            ORMPickUpAction: The SQL representation of the action.
            """
            return ORMPickUpAction(self.object_to_transport)

        def insert(self, session, *args, **kwargs) -> ORMPlaceAction:  # VERIFIED: Blueprint method
            """
            Insert the action into the database.
            
            Args:
            session: The database session.
            
            Returns:
            ORMPlaceAction: The inserted action.
            """
            action = super().insert(session)
            if self.object_to_transport:
                od = self.object_to_transport.insert(session)
                action.object = od.id
            else:
                action.object = None
            if self.source_location:
                position = Position(*self.source_location.position_as_list())
                orientation = Quaternion(*self.source_location.orientation_as_list())
                session.add(position)
                session.add(orientation)
                session.commit()
                action.source_position = position.id
                action.source_orientation = orientation.id
            else:
                action.source_position = None
                action.source_orientation = None
            if self.destination_location:
                position = Position(*self.destination_location.position_as_list())
                orientation = Quaternion(*self.destination_location.orientation_as_list())
                session.add(position)
                session.add(orientation)
                session.commit()
                action.destination_position = position.id
                action.destination_orientation = orientation.id
            else:
                action.destination_position = None
                action.destination_orientation = None
            session.add(action)
            session.commit()
            return action

    def __init__(  # VERIFIED: Blueprint method
        self,
        object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ],
        source_locations: List[Pose],
        destination_locations: List[Pose],
        resolver=None,
    ):
        """
        Initialize the TransportAction.
        
        Args:
        object_designator_description: The object designator description.
        source_locations: The source locations.
        destination_locations: The destination locations.
        resolver: The resolver.
        """
        super(TransportAction, self).__init__(resolver)
        self.object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ] = object_designator_description
        self.source_locations: List[Pose] = source_locations
        self.destination_locations: List[Pose] = destination_locations

    def ground(self) -> Action:  # VERIFIED: Blueprint method
        """
        Ground the action.
        
        Returns:
        Action: The grounded action.
        """
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )
        return self.Action(obj_desig, self.source_locations[0], self.destination_locations[0])

    def __iter__(self):  # VERIFIED: Blueprint method
        """
        Iterate over the action.
        
        Yields:
        Action: The action.
        """
        yield self.ground()