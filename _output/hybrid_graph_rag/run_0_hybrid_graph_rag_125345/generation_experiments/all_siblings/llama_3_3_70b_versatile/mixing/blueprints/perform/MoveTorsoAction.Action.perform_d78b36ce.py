# Node: MoveTorsoAction.perform
# ID: MoveTorsoAction.Action.perform_d78b36ce
# Score: 1.0
# Source: sibling

        @with_tree
        def perform(self) -> None:
            MoveJointsMotion(
                [robot_description.torso_joint], [self.position]
            ).resolve().perform()