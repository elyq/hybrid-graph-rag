# Node: ParkArmsAction.__init__
# ID: ParkArmsAction.__init___d78b36ce
# Score: 0.8284384121435822
# Source: framework

    def __init__(self, arms: List[Arms], resolver=None):
        super().__init__(resolver)
        self.arms: List[Arms] = arms