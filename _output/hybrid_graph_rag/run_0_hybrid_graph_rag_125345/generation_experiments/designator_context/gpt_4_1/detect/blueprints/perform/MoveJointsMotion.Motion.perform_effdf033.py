# Node: MoveJointsMotion.Motion.perform
# ID: MoveJointsMotion.Motion.perform_effdf033
# Score: 0.8998246192932129
# Source: framework

        def perform(self):
            pm_manager = ProcessModuleManager.get_manager()
            return pm_manager.move_joints().execute(self)