# Node: SetGripperAction.ground
# ID: SetGripperAction.ground_d78b36ce
# Score: 1.0
# Source: sibling

    def ground(self) -> Action:
        return self.Action(self.grippers[0], self.motions[0])