# Node: DetectingMotion.ground
# ID: DetectingMotion.ground_effdf033
# Score: 0.7643558770943173
# Source: framework

    def ground(self) -> Motion:
        return self.Motion(self.cmd, self.object_type)