# Node: MoveJointsMotion.Motion.perform
# ID: MoveJointsMotion.Motion.perform_effdf033
# Score: 0.8869239091873169
# Source: framework

        def perform(self):
            pm_manager = ProcessModuleManager.get_manager()
            return pm_manager.move_joints().execute(self)