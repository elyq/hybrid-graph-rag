# Node: LookAtAction.Action.perform
# ID: LookAtAction.Action.perform_d78b36ce
# Score: 0.8942203521728516
# Source: framework

        @with_tree
        def perform(self) -> None:
            LookingMotion(target=self.target).resolve().perform()