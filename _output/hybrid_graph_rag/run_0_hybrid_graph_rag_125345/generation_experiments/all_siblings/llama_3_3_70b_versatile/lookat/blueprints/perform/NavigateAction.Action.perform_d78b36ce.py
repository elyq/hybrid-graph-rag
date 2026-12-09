# Node: NavigateAction.perform
# ID: NavigateAction.Action.perform_d78b36ce
# Score: 1.0
# Source: sibling

        @with_tree
        def perform(self) -> None:
            MoveMotion(self.target_location).resolve().perform()