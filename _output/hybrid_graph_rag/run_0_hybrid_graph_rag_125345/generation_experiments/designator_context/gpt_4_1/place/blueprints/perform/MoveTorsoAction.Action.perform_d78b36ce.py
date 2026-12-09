# Node: MoveTorsoAction.Action.perform
# ID: MoveTorsoAction.Action.perform_d78b36ce
# Score: 0.8095753758835211
# Source: framework

        @with_tree
        def perform(self) -> None:
            MoveJointsMotion(
                [robot_description.torso_joint], [self.position]
            ).resolve().perform()