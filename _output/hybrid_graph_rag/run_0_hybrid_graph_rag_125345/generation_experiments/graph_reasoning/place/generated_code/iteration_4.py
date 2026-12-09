from dataclasses import dataclass
from typing import Optional

class PlaceAction(ActionDesignatorDescription):  # HIGH: Framework pattern  # VERIFIED: Blueprint decorator
    @dataclass  # VERIFIED: Blueprint decorator
    class Action(ActionDesignatorDescription.Action):
        object_to_place: ObjectDesignatorDescription.Object
        target_location: LocationDesignatorDescription
        arm_to_use: str
        placement_orientation: dict
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = None

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> None:  # VERIFIED: Blueprint method
            self.object_at_execution = self.object_to_place.data_copy()
            robot = BulletWorld.robot
            object = self.object_to_place.bullet_world_object
            target_pose = self.target_location.bullet_world_pose

            # Resolve the object_to_place designator to obtain the object's current pose
            object_pose = object.get_pose()

            # Resolve the target_location designator to get the desired placement pose
            target_pose = self.target_location.bullet_world_pose

            # Use the MoveTCPMotion API to move the arm to the target location
            MoveTCPMotion(target_pose, self.arm_to_use).resolve().perform()

            # Use the MoveGripperMotion API to open the gripper and release the object
            MoveGripperMotion(motion="open", gripper=self.arm_to_use).resolve().perform()

            # Update the object's pose in the BulletWorld to reflect its new location
            object.set_pose(target_pose)

            try:
                # Perform the motion with the prepose and open gripper
                MoveTCPMotion(target_pose, self.arm_to_use).resolve().perform()
                MoveGripperMotion(motion="open", gripper=self.arm_to_use).resolve().perform()
            except Exception as e:
                print(f"Error occurred during placement: {e}")

        def to_sql(self) -> ORMPickUpAction:  # VERIFIED: Blueprint method
            return ORMPickUpAction(self.arm_to_use, self.placement_orientation)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):  # VERIFIED: Blueprint method
            action = super().insert(session)
            if self.object_at_execution:
                od = self.object_at_execution.insert(session)
                action.object = od.id
            else:
                action.object = None

            session.add(action)
            session.commit()

            return action

    def __init__(self, object_to_place: ObjectDesignatorDescription, target_location: LocationDesignatorDescription, arm_to_use: str, placement_orientation: dict):  # VERIFIED: Blueprint method
        super().__init__()
        self.object_to_place = object_to_place
        self.target_location = target_location
        self.arm_to_use = arm_to_use
        self.placement_orientation = placement_orientation

    def ground(self) -> Action:  # VERIFIED: Blueprint method
        obj_desig = self.object_to_place.resolve()
        return self.Action(obj_desig, self.target_location, self.arm_to_use, self.placement_orientation)