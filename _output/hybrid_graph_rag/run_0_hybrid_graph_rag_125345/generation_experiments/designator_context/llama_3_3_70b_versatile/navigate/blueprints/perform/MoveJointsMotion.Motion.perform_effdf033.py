# Node: MoveJointsMotion.Motion.perform
# ID: MoveJointsMotion.Motion.perform_effdf033
# Score: 0.8846757411956787
# Source: framework

        def perform(self):
            pm_manager = ProcessModuleManager.get_manager()
            return pm_manager.move_joints().execute(self)