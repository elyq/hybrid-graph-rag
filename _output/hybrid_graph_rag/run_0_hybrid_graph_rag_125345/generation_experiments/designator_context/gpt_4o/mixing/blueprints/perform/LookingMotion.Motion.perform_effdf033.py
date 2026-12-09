# Node: LookingMotion.Motion.perform
# ID: LookingMotion.Motion.perform_effdf033
# Score: 0.8581157150762007
# Source: framework

        def perform(self):
            pm_manager = ProcessModuleManager.get_manager()
            return pm_manager.looking().execute(self)