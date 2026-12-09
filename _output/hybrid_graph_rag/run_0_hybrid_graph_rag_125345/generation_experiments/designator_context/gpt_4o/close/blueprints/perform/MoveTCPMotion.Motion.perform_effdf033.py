# Node: MoveTCPMotion.Motion.perform
# ID: MoveTCPMotion.Motion.perform_effdf033
# Score: 0.7038097466551632
# Source: framework

        def perform(self):
            pm_manager = ProcessModuleManager.get_manager()
            return pm_manager.move_tcp().execute(self)