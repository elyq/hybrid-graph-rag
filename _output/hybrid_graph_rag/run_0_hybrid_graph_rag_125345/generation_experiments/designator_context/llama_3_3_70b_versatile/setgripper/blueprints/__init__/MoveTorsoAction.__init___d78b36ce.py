# Node: MoveTorsoAction.__init__
# ID: MoveTorsoAction.__init___d78b36ce
# Score: 1.0
# Source: sibling

    def __init__(self, positions: List[float], resolver=None):
        super().__init__(resolver)
        self.positions: List[float] = positions