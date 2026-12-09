# Node: NavigateAction.Action.perform
# ID: NavigateAction.Action.perform_d78b36ce
# Score: 0.8236032810135252
# Source: framework

        @with_tree
        def perform(self) -> None:
            MoveMotion(self.target_location).resolve().perform()