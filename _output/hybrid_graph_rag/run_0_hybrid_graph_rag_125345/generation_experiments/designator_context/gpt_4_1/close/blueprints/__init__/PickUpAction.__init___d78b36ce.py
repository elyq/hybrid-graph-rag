# Node: PickUpAction.__init__
# ID: PickUpAction.__init___d78b36ce
# Score: 1.0
# Source: sibling

    def __init__(
        self,
        object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ],
        arms: List[str],
        grasps: List[str],
        resolver=None,
    ):
        super().__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = (
            object_designator_description
        )
        self.arms: List[str] = arms
        self.grasps: List[str] = grasps