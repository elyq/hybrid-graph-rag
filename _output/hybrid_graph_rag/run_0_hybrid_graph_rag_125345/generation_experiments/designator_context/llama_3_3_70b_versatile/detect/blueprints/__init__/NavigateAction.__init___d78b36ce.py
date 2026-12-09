# Node: NavigateAction.__init__
# ID: NavigateAction.__init___d78b36ce
# Score: 1.0
# Source: sibling

    def __init__(self, target_locations: List[Pose], resolver=None):
        super(NavigateAction, self).__init__(resolver)
        self.target_locations: List[Pose] = target_locations