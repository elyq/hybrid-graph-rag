# Node: ObjectDesignatorDescription.Object.__post_init__
# ID: ObjectDesignatorDescription.Object.__post_init___d4f3c57e
# Score: 0.759716743022012
# Source: framework

        def __post_init__(self):
            if self.bullet_world_object:
                self._pose = self.bullet_world_object.get_pose