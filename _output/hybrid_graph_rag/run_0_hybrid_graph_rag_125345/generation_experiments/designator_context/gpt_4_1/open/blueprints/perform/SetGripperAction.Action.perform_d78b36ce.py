# Node: SetGripperAction.Action.perform
# ID: SetGripperAction.Action.perform_d78b36ce
# Score: 0.9204860925674438
# Source: framework

        @with_tree
        def perform(self) -> None:
            MoveGripperMotion(
                gripper=self.gripper, motion=self.motion
            ).resolve().perform()