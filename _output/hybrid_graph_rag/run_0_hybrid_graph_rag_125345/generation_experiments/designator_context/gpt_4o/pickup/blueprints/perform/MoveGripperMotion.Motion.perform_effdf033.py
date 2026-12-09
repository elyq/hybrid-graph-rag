# Node: MoveGripperMotion.Motion.perform
# ID: MoveGripperMotion.Motion.perform_effdf033
# Score: 0.8286486187518676
# Source: framework

        def perform(self):
            pm_manager = ProcessModuleManager.get_manager()
            return pm_manager.move_gripper().execute(self)