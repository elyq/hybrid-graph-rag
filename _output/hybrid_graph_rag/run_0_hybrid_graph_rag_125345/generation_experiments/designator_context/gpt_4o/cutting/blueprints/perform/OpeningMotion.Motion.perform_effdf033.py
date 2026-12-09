# Node: OpeningMotion.Motion.perform
# ID: OpeningMotion.Motion.perform_effdf033
# Score: 0.7747327041421888
# Source: framework

        def perform(self):
            pm_manager = ProcessModuleManager.get_manager()
            return pm_manager.open().execute(self)