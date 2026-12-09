# Node: DetectingMotion.Motion.perform
# ID: DetectingMotion.Motion.perform_effdf033
# Score: 0.7386914927008139
# Source: framework

        def perform(self):
            pm_manager = ProcessModuleManager.get_manager()
            bullet_world_object = pm_manager.detecting().execute(self)
            if not bullet_world_object:
                raise PerceptionObjectNotFound(
                    f"Could not find an object with the type {self.object_type} in the FOV of the robot")
            return ObjectDesignatorDescription.Object(bullet_world_object.name, bullet_world_object.type,
                                                      bullet_world_object)