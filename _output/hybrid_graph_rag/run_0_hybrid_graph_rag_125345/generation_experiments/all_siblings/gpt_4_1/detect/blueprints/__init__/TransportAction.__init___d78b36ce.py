# Node: TransportAction.__init__
# ID: TransportAction.__init___d78b36ce
# Score: 1.0
# Source: sibling

    def __init__(
        self,
        object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ],
        arms: List[str],
        target_locations: List[Pose],
        resolver=None,
    ):
        super(TransportAction, self).__init__(resolver)
        self.object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ] = object_designator_description
        self.arms: List[str] = arms
        self.target_locations: List[Pose] = target_locations