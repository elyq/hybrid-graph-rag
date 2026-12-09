# Node: CloseAction.perform
# ID: CloseAction.Action.perform_d78b36ce
# Score: 1.0
# Source: sibling

        def perform(self) -> Any:
            MoveTCPMotion(
                self.object_designator.part_pose, self.arm
            ).resolve().perform()
            ClosingMotion(self.object_designator, self.arm).resolve().perform()