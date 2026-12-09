# Node: OpenAction.ground
# ID: OpenAction.ground_d78b36ce
# Score: 1.0
# Source: sibling

    def ground(self) -> Action:
        return self.Action(self.object_designator_description.resolve(), self.arms[0])