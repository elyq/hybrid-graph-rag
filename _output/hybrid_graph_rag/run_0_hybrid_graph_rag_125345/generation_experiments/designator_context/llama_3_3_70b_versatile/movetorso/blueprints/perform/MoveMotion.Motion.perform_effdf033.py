# Node: MoveMotion.Motion.perform
# ID: MoveMotion.Motion.perform_effdf033
# Score: 0.8878680467605591
# Source: framework

        def perform(self):
            pm_manager = ProcessModuleManager.get_manager()
            return pm_manager.navigate().execute(self)