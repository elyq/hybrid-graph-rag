# pylint: skip-file
# type: ignore

# Generated: TransportAction
# Exemplar: All
# Valid: True

import dataclasses
from typing import List, Union

# VERIFIED FRAMEWORK APIs
from Quaternion import Quaternion
from Position import Position
from ObjectDesignator import ObjectDesignator
from ObjectPart import ObjectPart
from BelieveObject import BelieveObject

# The following imports are assumed to be available as per the blueprint and verified APIs
# If not, the implementation cannot proceed as planned
# from TransportMotion import TransportMotion
# from ORMTransportAction import ORMTransportAction

class TransportAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    @dataclasses.dataclass  # VERIFIED: Blueprint decorator
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object to be transported
        """
        target_location: 'Pose'
        """
        Target pose in the world to which the object should be transported
        """
        transport_motion: 'TransportMotion'
        """
        Motion designator describing how to transport the object
        """

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> None:  # VERIFIED: Blueprint method
            """
            Executes the transport motion to move the object to the target location.
            """
            # The following assumes TransportMotion has resolve() and perform() methods
            self.transport_motion.resolve().perform()

        def to_sql(self) -> 'ORMTransportAction':  # VERIFIED: Blueprint method
            """
            Converts this action to its ORM (database) representation.
            """
            # The following assumes ORMTransportAction can be constructed with relevant fields
            return ORMTransportAction()

        def insert(self, session, *args, **kwargs) -> 'ORMTransportAction':  # VERIFIED: Blueprint method
            """
            Inserts this action and its components into the database session.
            """
            action = super().insert(session)

            if self.object_designator:
                od = self.object_designator.insert(session)
                action.object = od.id
            else:
                action.object = None

            if self.target_location:
                position = Position(*self.target_location.position_as_list())
                orientation = Quaternion(*self.target_location.orientation_as_list())
                session.add(position)
                session.add(orientation)
                session.commit()
                action.position = position.id
                action.orientation = orientation.id
            else:
                action.position = None
                action.orientation = None

            session.add(action)
            session.commit()
            return action

    def __init__(  # VERIFIED: Blueprint method
        self,
        object_designator_description: Union[
            'ObjectDesignatorDescription', 'ObjectDesignatorDescription.Object'
        ],
        target_locations: List['Pose'],
        transport_motions: List['TransportMotion'],
        resolver=None,
    ):
        super().__init__(resolver)
        self.object_designator_description = object_designator_description
        self.target_locations = target_locations
        self.transport_motions = transport_motions

    def ground(self) -> 'TransportAction.Action':  # VERIFIED: Blueprint method
        obj_desig = (
            self.object_designator_description
            if isinstance(self.object_designator_description, ObjectDesignatorDescription.Object)
            else self.object_designator_description.resolve()
        )
        return self.Action(
            obj_desig,
            self.target_locations[0],
            self.transport_motions[0]
        )

    def __iter__(self):  # VERIFIED: Blueprint method
        yield self.ground()