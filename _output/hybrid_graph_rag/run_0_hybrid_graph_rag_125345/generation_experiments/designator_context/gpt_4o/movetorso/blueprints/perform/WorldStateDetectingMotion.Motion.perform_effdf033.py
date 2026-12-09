# Node: WorldStateDetectingMotion.Motion.perform
# ID: WorldStateDetectingMotion.Motion.perform_effdf033
# Score: 0.6786683082580567
# Source: framework

        def perform(self):
            pm_manager = ProcessModuleManager.get_manager()
            return pm_manager.world_state_detecting().execute(self)