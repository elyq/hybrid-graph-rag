# Node: MoveGripperMotion.Motion.perform
# ID: MoveGripperMotion.Motion.perform_effdf033
# Score: 0.8247706639126609
# Source: framework

        def perform(self):
            pm_manager = ProcessModuleManager.get_manager()
            return pm_manager.move_gripper().execute(self)