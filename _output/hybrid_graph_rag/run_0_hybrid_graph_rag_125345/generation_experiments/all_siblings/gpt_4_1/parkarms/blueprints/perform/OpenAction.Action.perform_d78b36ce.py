# Node: OpenAction.perform
# ID: OpenAction.Action.perform_d78b36ce
# Score: 1.0
# Source: sibling

        @with_tree
        def perform(self) -> Any:
            MoveTCPMotion(
                self.object_designator.part_pose, self.arm
            ).resolve().perform()
            OpeningMotion(self.object_designator, self.arm).resolve().perform()