# Node: CuttingAction.ground
# ID: CuttingAction.ground_d78b36ce
# Score: 1.0
# Source: sibling

    def ground(self) -> Action:
        return next(iter(self))