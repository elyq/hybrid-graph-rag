# Node: MoveArmJointsMotion.Motion.perform
# ID: MoveArmJointsMotion.Motion.perform_effdf033
# Score: 0.9074487357145979
# Source: framework

        def perform(self):
            pm_manager = ProcessModuleManager.get_manager()
            return pm_manager.move_arm_joints().execute(self)