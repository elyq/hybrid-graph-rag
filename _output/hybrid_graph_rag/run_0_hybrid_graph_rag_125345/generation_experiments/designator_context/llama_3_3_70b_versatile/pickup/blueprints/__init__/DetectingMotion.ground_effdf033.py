# Node: DetectingMotion.ground
# ID: DetectingMotion.ground_effdf033
# Score: 0.738908920406298
# Source: framework

    def ground(self) -> Motion:
        return self.Motion(self.cmd, self.object_type)