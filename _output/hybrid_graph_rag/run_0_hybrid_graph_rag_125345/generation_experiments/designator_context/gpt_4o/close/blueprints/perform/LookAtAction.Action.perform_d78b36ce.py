# Node: LookAtAction.Action.perform
# ID: LookAtAction.Action.perform_d78b36ce
# Score: 0.6628129959106446
# Source: framework

        @with_tree
        def perform(self) -> None:
            LookingMotion(target=self.target).resolve().perform()