# Node: DetectAction.__init__
# ID: DetectAction.__init___d78b36ce
# Score: 1.0
# Source: sibling

    def __init__(
        self, object_designator_description: ObjectDesignatorDescription, resolver=None
    ):
        super(DetectAction, self).__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = (
            object_designator_description
        )