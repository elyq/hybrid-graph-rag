# Node: MoveTorsoAction.Action.perform
# ID: MoveTorsoAction.Action.perform_d78b36ce
# Score: 0.7954714732141299
# Source: framework

        @with_tree
        def perform(self) -> None:
            MoveJointsMotion(
                [robot_description.torso_joint], [self.position]
            ).resolve().perform()