# Node: ClosingMotion.Motion.perform
# ID: ClosingMotion.Motion.perform_effdf033
# Score: 0.7534599015627412
# Source: framework

        def perform(self):
            pm_manager = ProcessModuleManager.get_manager()
            return pm_manager.close().execute(self)