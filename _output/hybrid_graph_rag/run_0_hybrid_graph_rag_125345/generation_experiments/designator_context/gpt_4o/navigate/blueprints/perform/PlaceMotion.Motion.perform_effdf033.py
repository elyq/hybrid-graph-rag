# Node: PlaceMotion.Motion.perform
# ID: PlaceMotion.Motion.perform_effdf033
# Score: 0.6646512352896404
# Source: framework

        def perform(self):
            pm_manager = ProcessModuleManager.get_manager()
            return pm_manager.place().execute(self)