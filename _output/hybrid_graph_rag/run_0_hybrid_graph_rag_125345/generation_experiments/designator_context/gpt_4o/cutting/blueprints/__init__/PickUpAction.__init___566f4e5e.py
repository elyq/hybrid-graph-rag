# Node: PickUpAction.__init__
# ID: PickUpAction.__init___566f4e5e
# Score: 0.826010249892807
# Source: framework

    def __init__(self, arm: str, grasp: str):
        super(PickUpAction, self).__init__()
        self.arm = arm
        self.grasp = grasp