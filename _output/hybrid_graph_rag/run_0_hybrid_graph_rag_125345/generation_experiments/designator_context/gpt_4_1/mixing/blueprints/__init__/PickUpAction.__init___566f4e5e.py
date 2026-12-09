# Node: PickUpAction.__init__
# ID: PickUpAction.__init___566f4e5e
# Score: 0.8252848613658905
# Source: framework

    def __init__(self, arm: str, grasp: str):
        super(PickUpAction, self).__init__()
        self.arm = arm
        self.grasp = grasp