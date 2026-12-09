# Node: OpenAction.Action.perform
# ID: OpenAction.Action.perform_d78b36ce
# Score: 0.7968704146153416
# Source: framework

        @with_tree
        def perform(self) -> Any:
            MoveTCPMotion(
                self.object_designator.part_pose, self.arm
            ).resolve().perform()
            OpeningMotion(self.object_designator, self.arm).resolve().perform()