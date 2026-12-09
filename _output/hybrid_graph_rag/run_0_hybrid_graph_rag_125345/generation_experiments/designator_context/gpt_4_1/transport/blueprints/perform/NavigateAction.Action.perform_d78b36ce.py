# Node: NavigateAction.Action.perform
# ID: NavigateAction.Action.perform_d78b36ce
# Score: 0.8346842613144285
# Source: framework

        @with_tree
        def perform(self) -> None:
            MoveMotion(self.target_location).resolve().perform()