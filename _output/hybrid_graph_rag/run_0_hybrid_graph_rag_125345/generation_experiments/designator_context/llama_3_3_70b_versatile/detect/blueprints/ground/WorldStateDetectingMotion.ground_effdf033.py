# Node: WorldStateDetectingMotion.ground
# ID: WorldStateDetectingMotion.ground_effdf033
# Score: 0.7307433772624052
# Source: framework

    def ground(self) -> Motion:
        return self.Motion(self.cmd, self.object_type)