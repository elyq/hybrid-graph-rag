# Node: SetGripperAction.__init__
# ID: SetGripperAction.__init___d78b36ce
# Score: 1.0
# Source: sibling

    def __init__(self, grippers: List[str], motions: List[str], resolver=None):
        super(SetGripperAction, self).__init__(resolver)
        self.grippers: List[str] = grippers
        self.motions: List[str] = motions