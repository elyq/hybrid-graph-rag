# Node: MoveTorsoAction.Action.perform
# ID: MoveTorsoAction.Action.perform_d78b36ce
# Score: 0.7823234087408408
# Source: framework

        @with_tree
        def perform(self) -> None:
            MoveJointsMotion(
                [robot_description.torso_joint], [self.position]
            ).resolve().perform()