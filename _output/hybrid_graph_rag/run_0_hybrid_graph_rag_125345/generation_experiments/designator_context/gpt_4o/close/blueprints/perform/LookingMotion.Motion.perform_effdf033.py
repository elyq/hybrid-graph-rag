# Node: LookingMotion.Motion.perform
# ID: LookingMotion.Motion.perform_effdf033
# Score: 0.8555393639104292
# Source: framework

        def perform(self):
            pm_manager = ProcessModuleManager.get_manager()
            return pm_manager.looking().execute(self)