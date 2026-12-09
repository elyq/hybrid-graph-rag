# Node: LookAtAction.__init__
# ID: LookAtAction.__init___d78b36ce
# Score: 1.0
# Source: sibling

    def __init__(self, targets: List[Pose], resolver=None):
        super(LookAtAction, self).__init__(resolver)
        self.targets: List[Pose] = targets