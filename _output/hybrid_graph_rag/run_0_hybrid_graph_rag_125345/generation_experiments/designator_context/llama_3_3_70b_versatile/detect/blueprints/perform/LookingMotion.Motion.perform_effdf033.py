# Node: LookingMotion.Motion.perform
# ID: LookingMotion.Motion.perform_effdf033
# Score: 0.865182441760771
# Source: framework

        def perform(self):
            pm_manager = ProcessModuleManager.get_manager()
            return pm_manager.looking().execute(self)