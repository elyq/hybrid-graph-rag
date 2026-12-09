# Node: PickUpMotion.Motion.perform
# ID: PickUpMotion.Motion.perform_effdf033
# Score: 0.6633717298507691
# Source: framework

        def perform(self):
            pm_manager = ProcessModuleManager.get_manager()
            return pm_manager.pick_up().execute(self)