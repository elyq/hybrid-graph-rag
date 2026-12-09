# Node: ParkArmsAction.perform
# ID: ParkArmsAction.Action.perform_d78b36ce
# Score: 1.0
# Source: sibling

        @with_tree
        def perform(self) -> None:
            # Create the keyword arguments
            kwargs = {}

            # Add park left arm if wanted
            if self.arm in [Arms.LEFT, Arms.BOTH]:
                kwargs["left_arm_config"] = "park"

            # Add park right arm if wanted
            if self.arm in [Arms.RIGHT, Arms.BOTH]:
                kwargs["right_arm_config"] = "park"

            MoveArmJointsMotion(**kwargs).resolve().perform()