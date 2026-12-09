# Node: LookAtAction.perform
# ID: LookAtAction.Action.perform_d78b36ce
# Score: 1.0
# Source: sibling

        @with_tree
        def perform(self) -> None:
            LookingMotion(target=self.target).resolve().perform()