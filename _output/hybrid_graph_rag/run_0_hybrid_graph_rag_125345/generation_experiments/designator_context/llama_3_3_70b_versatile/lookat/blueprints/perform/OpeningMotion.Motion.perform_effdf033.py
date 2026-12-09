# Node: OpeningMotion.Motion.perform
# ID: OpeningMotion.Motion.perform_effdf033
# Score: 0.7957509471431141
# Source: framework

        def perform(self):
            pm_manager = ProcessModuleManager.get_manager()
            return pm_manager.open().execute(self)