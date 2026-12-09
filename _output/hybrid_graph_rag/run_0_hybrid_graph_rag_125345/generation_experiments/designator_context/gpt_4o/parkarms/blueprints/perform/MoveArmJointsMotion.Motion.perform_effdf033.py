# Node: MoveArmJointsMotion.Motion.perform
# ID: MoveArmJointsMotion.Motion.perform_effdf033
# Score: 0.8918419747358992
# Source: framework

        def perform(self):
            pm_manager = ProcessModuleManager.get_manager()
            return pm_manager.move_arm_joints().execute(self)