# Node: MoveArmJointsMotion.Motion.perform
# ID: MoveArmJointsMotion.Motion.perform_effdf033
# Score: 0.8427958091958498
# Source: framework

        def perform(self):
            pm_manager = ProcessModuleManager.get_manager()
            return pm_manager.move_arm_joints().execute(self)