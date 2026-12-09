# Node: PickUpAction.__init__
# ID: PickUpAction.__init___566f4e5e
# Score: 0.7658973005883765
# Source: framework

    def __init__(self, arm: str, grasp: str):
        super(PickUpAction, self).__init__()
        self.arm = arm
        self.grasp = grasp