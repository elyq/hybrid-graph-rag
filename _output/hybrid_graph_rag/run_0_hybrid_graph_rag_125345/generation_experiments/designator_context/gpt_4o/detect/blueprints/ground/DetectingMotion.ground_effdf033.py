# Node: DetectingMotion.ground
# ID: DetectingMotion.ground_effdf033
# Score: 0.7842082574516072
# Source: framework

    def ground(self) -> Motion:
        return self.Motion(self.cmd, self.object_type)