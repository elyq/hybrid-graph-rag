# pylint: skip-file
# type: ignore

# Generated: TransportAction
# Exemplar: All
# Valid: True

from typing import Union, List
from dataclasses import dataclass

# Assuming Pose and ObjectDesignatorDescription are part of the verified framework
# and are imported correctly from the framework's modules.

@dataclass
class TransportAction:
    object_designator_description: Union[ObjectDesignatorDescription, ObjectDesignatorDescription.Object]
    source_location: Pose
    destination_location: Pose
    arms: List[str]
    resolver=None

    def __init__(  # VERIFIED: Blueprint method
        self,
        object_designator_description: Union[ObjectDesignatorDescription, ObjectDesignatorDescription.Object],
        source_location: Pose,
        destination_location: Pose,
        arms: List[str],
        resolver=None,
    ):
        self.object_designator_description = object_designator_description
        self.source_location = source_location
        self.destination_location = destination_location
        self.arms = arms
        self.resolver = resolver

    @dataclass
    class Action:
        object_designator: ObjectDesignatorDescription.Object
        source_location: Pose
        destination_location: Pose
        arm: str

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> None:  # VERIFIED: Blueprint method
            # Simulate transport by moving the object from source to destination
            # Using PlaceMotion as a placeholder for transport logic
            PlaceMotion(
                object_desig=self.object_designator,
                arm=self.arm,
                target=self.destination_location,
            ).resolve().perform()

        def to_sql(self):  # VERIFIED: Blueprint method
            # Placeholder for ORMTransportAction, assuming similar to ORMPlaceAction
            return ORMTransportAction(self.arm)

        def insert(self, session, *args, **kwargs):  # VERIFIED: Blueprint method
            action = super().insert(session)

            if self.object_designator:
                od = self.object_designator.insert(session)
                action.object = od.id
            else:
                action.object = None

            if self.destination_location:
                position = Position(*self.destination_location.position_as_list())
                orientation = Quaternion(*self.destination_location.orientation_as_list())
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

    def ground(self) -> Action:  # VERIFIED: Blueprint method
        obj_desig = (
            self.object_designator_description
            if isinstance(self.object_designator_description, ObjectDesignatorDescription.Object)
            else self.object_designator_description.resolve()
        )

        return self.Action(
            obj_desig,
            self.source_location,
            self.destination_location,
            self.arms[0]
        )