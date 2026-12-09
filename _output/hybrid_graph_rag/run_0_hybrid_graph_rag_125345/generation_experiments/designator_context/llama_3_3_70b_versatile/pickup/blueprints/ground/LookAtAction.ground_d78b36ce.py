# Node: LookAtAction.ground
# ID: LookAtAction.ground_d78b36ce
# Score: 1.0
# Source: sibling

    def ground(self) -> Action:
        return self.Action(self.targets[0])