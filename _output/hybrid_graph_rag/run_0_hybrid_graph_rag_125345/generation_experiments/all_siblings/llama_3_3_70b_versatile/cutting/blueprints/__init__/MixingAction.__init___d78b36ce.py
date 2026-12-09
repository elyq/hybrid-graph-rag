# Node: MixingAction.__init__
# ID: MixingAction.__init___d78b36ce
# Score: 1.0
# Source: sibling

    def __init__(
        self,
        object_designator_description: ObjectDesignatorDescription,
        object_tool_designator_description: ObjectDesignatorDescription,
        arms: List[str],
        grasps: List[str],
        resolver=None,
    ):
        super(MixingAction, self).__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = (
            object_designator_description
        )
        self.object_tool_designator_description: ObjectDesignatorDescription = (
            object_tool_designator_description
        )
        self.arms: List[str] = arms
        self.grasps: List[str] = grasps