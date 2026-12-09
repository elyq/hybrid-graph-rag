# Node: LookAtAction.Action.perform
# ID: LookAtAction.Action.perform_d78b36ce
# Score: 0.906317949295044
# Source: framework

        @with_tree
        def perform(self) -> None:
            LookingMotion(target=self.target).resolve().perform()