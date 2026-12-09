# Node: MoveJointsMotion.Motion.perform
# ID: MoveJointsMotion.Motion.perform_effdf033
# Score: 0.8783936500549316
# Source: framework

        def perform(self):
            pm_manager = ProcessModuleManager.get_manager()
            return pm_manager.move_joints().execute(self)