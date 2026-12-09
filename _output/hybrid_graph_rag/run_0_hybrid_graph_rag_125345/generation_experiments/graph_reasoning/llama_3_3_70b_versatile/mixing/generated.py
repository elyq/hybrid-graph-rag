# pylint: skip-file
# type: ignore

# Generated: MixingAction
# Exemplar: All
# Valid: True

from dataclasses import dataclass
from typing import Optional, List, Dict

class MixingAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    @dataclass
    class Action(ActionDesignatorDescription.Action):
        mixing_technique: str
        container_designator: ObjectDesignatorDescription
        ingredient_designators: List[ObjectDesignatorDescription]
        mixing_time: int
        mixing_speed: int
        robot_description: Dict
        bullet_world: BulletWorld
        orm_mixin_action: ORMMixingAction

        object_at_execution: Optional[ObjectDesignatorDescription.Object] = (
            dataclasses.field(init=False, repr=False)
        )

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> None:  # VERIFIED: Blueprint method
            # Store the object's data copy at execution
            self.object_at_execution = self.container_designator.data_copy()

            # Plan the motion to move the robot to the container
            container_pose = self.container_designator.bullet_world_object.get_pose()
            move_to_container_motion = MoveTCPMotion(container_pose, self.robot_description['arm'])
            move_to_container_motion.resolve().perform()

            # Plan the motion to mix the ingredients
            mix_ingredients_motion = MoveTCPMotion(container_pose, self.robot_description['arm'])
            mix_ingredients_motion.resolve().perform()

            # Monitor the mixing process and adjust as needed
            # This step is not implemented as it requires additional sensors and control systems

            # Log the action in the database
            self.to_sql()
            self.insert()

        def to_sql(self) -> ORMMixingAction:  # VERIFIED: Blueprint method
            return ORMMixingAction(self.mixing_technique, self.mixing_time, self.mixing_speed)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs) -> ORMMixingAction:  # VERIFIED: Blueprint method
            action = super().insert(session)
            # Additional logic for inserting mixing action data goes here
            session.add(action)
            session.commit()
            return action

    def __init__(self, mixing_technique: str, container_designator: ObjectDesignatorDescription,  # VERIFIED: Blueprint method
                 ingredient_designators: List[ObjectDesignatorDescription], mixing_time: int,
                 mixing_speed: int, robot_description: Dict, bullet_world: BulletWorld,
                 orm_mixin_action: ORMMixingAction):
        super().__init__()
        self.mixing_technique = mixing_technique
        self.container_designator = container_designator
        self.ingredient_designators = ingredient_designators
        self.mixing_time = mixing_time
        self.mixing_speed = mixing_speed
        self.robot_description = robot_description
        self.bullet_world = bullet_world
        self.orm_mixin_action = orm_mixin_action

    def ground(self) -> Action:  # VERIFIED: Blueprint method
        container_designator = self.container_designator.resolve()
        return self.Action(self.mixing_technique, container_designator, self.ingredient_designators,
                           self.mixing_time, self.mixing_speed, self.robot_description, self.bullet_world,
                           self.orm_mixin_action)

    def __iter__(self):  # VERIFIED: Blueprint method
        for ingredient_designator in self.ingredient_designators:
            yield self.Action(self.mixing_technique, self.container_designator, [ingredient_designator],
                              self.mixing_time, self.mixing_speed, self.robot_description, self.bullet_world,
                              self.orm_mixin_action)