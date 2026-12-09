# Node: CuttingAction.__init__
# ID: CuttingAction.__init___d78b36ce
# Score: 0.8251228305561393
# Source: framework

    def __init__(
        self,
        object_designator_description: ObjectDesignatorDescription,
        arms: List[str],
        grasps: List[str],
        resolver=None,
    ):
        super(CuttingAction, self).__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = (
            object_designator_description
        )
        self.arms: List[str] = arms
        self.grasps: List[str] = grasps