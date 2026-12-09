# Node: CloseAction.Action.perform
# ID: CloseAction.Action.perform_d78b36ce
# Score: 0.8738712072372437
# Source: framework

        def perform(self) -> Any:
            MoveTCPMotion(
                self.object_designator.part_pose, self.arm
            ).resolve().perform()
            ClosingMotion(self.object_designator, self.arm).resolve().perform()