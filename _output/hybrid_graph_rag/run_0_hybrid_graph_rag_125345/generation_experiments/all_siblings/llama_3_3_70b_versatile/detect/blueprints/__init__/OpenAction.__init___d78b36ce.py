# Node: OpenAction.__init__
# ID: OpenAction.__init___d78b36ce
# Score: 1.0
# Source: sibling

    def __init__(
        self, object_designator_description: ObjectPart, arms: List[str], resolver=None
    ):
        super(OpenAction, self).__init__(resolver)
        self.object_designator_description: ObjectPart = object_designator_description
        self.arms: List[str] = arms