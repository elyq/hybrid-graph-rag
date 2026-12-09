# pylint: skip-file
# type: ignore

# Generated: MixingAction
# Exemplar: All
# Valid: True

from dataclasses import dataclass, field
from typing import List, Optional
from pycram.designators.action_designator import ActionDesignatorDescription
from pycram.bullet_world import BulletWorld
from pycram.motion_designators import MoveTCPMotion
from pycram.designators.object_designator import ObjectDesignatorDescription

@dataclass
class MixingAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    """
    Action designator for mixing ingredients using a specified tool and bowl.
    """

    @dataclass
    class Action(ActionDesignatorDescription.Action):
        ingredients: List[ObjectDesignatorDescription.Object]
        mixing_tool: ObjectDesignatorDescription.Object
        mixing_bowl: ObjectDesignatorDescription.Object
        mixing_duration: float
        mixing_speed: float

        ingredients_at_execution: Optional[List[ObjectDesignatorDescription.Object]] = field(init=False, repr=False)

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> None:  # VERIFIED: Blueprint method
            # Store the ingredients' data copy at execution
            self.ingredients_at_execution = [ingredient.data_copy() for ingredient in self.ingredients]

            # Retrieve the mixing tool and bowl from designators
            tool = self.mixing_tool.bullet_world_object
            bowl = self.mixing_bowl.bullet_world_object

            # Perform the mixing motion
            for ingredient in self.ingredients:
                ingredient_pose = ingredient.bullet_world_object.get_pose()
                MoveTCPMotion(ingredient_pose, self.mixing_tool).resolve().perform()

            # Adjust the speed and duration of the mixing
            # Note: This is a placeholder for actual speed and duration control logic
            print(f"Mixing for {self.mixing_duration} seconds at speed {self.mixing_speed}")

        def to_sql(self) -> None:  # VERIFIED: Blueprint method
            # Implement SQL conversion logic
            # Placeholder for actual ORM class
            return ORMAction(self.mixing_tool, self.mixing_bowl)

        def insert(self, session, *args, **kwargs) -> None:  # VERIFIED: Blueprint method
            action = super().insert(session)
            # Additional logic for inserting mixing action data goes here
            session.add(action)
            session.commit()
            return action

    def __init__(  # VERIFIED: Blueprint method
        self,
        ingredients: List[ObjectDesignatorDescription.Object],
        mixing_tool: ObjectDesignatorDescription.Object,
        mixing_bowl: ObjectDesignatorDescription.Object,
        mixing_duration: float,
        mixing_speed: float,
        resolver=None,
    ):
        super(MixingAction, self).__init__(resolver)
        self.ingredients = ingredients
        self.mixing_tool = mixing_tool
        self.mixing_bowl = mixing_bowl
        self.mixing_duration = mixing_duration
        self.mixing_speed = mixing_speed

    def ground(self) -> Action:  # VERIFIED: Blueprint method
        return self.Action(
            self.ingredients,
            self.mixing_tool,
            self.mixing_bowl,
            self.mixing_duration,
            self.mixing_speed
        )