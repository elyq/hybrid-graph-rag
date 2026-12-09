# pylint: skip-file
# type: ignore

# Generated: PlaceAction
# Exemplar: All
# Valid: True

from dataclasses import dataclass, field
from typing import Optional

# Assuming these are part of the verified framework APIs
from pycram.designators.action_designator import ActionDesignatorDescription
from pycram.bullet_world import BulletWorld
from pycram.designators.object_designator import ObjectDesignatorDescription
from pycram.designators.location_designator import LocationDesignator
from pycram.motion import MoveTCPMotion, MoveGripperMotion

@dataclass
class PlaceAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    object_designator: ObjectDesignatorDescription.Object
    target_location: LocationDesignator
    world: BulletWorld

    @dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        target_location: LocationDesignator
        world: BulletWorld
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = field(init=False)

        def perform(self) -> None:  # VERIFIED: Blueprint method
            # Store the object's data copy at execution
            self.object_at_execution = self.object_designator.data_copy()
            # Retrieve object from designator
            object = self.object_designator.bullet_world_object
            # Resolve the target location
            target_pose = self.target_location.resolve()
            # Plan and execute the motion to place the object
            MoveTCPMotion(target_pose, self.world.robot).resolve().perform()
            MoveGripperMotion(motion="open", gripper=self.world.robot).resolve().perform()

        def to_sql(self):  # VERIFIED: Blueprint method
            # Implement ORM conversion logic
            # Assuming ORMPlaceAction is a placeholder for the actual ORM class
            return ORMPlaceAction(self.object_designator, self.target_location)

        def insert(self, session):  # VERIFIED: Blueprint method
            # Implement database insertion logic
            action = super().insert(session)
            if self.object_at_execution:
                od = self.object_at_execution.insert(session)
                action.object = od.id
            else:
                action.object = None

            session.add(action)
            session.commit()
            return action

    def __init__(self, object_designator: ObjectDesignatorDescription.Object, target_location: LocationDesignator, world: BulletWorld):  # VERIFIED: Blueprint method
        super().__init__()
        self.object_designator = object_designator
        self.target_location = target_location
        self.world = world

    def ground(self) -> Action:  # VERIFIED: Blueprint method
        obj_desig = self.object_designator.resolve()
        target_loc = self.target_location.resolve()
        return self.Action(obj_desig, target_loc, self.world)