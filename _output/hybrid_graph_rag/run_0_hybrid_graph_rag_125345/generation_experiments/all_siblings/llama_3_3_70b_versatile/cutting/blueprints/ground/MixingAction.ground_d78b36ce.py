# Node: MixingAction.ground
# ID: MixingAction.ground_d78b36ce
# Score: 1.0
# Source: sibling

    def ground(self) -> Action:
        return self.Action(
            self.object_designator_description.ground(),
            self.object_tool_designator_description.ground(),
            self.arms[0],
            self.grasps[0],
        )