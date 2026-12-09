# Node: DetectAction.Action.perform
# ID: DetectAction.Action.perform_d78b36ce
# Score: 0.9179444313049316
# Source: framework

        @with_tree
        def perform(self) -> Any:
            return (
                DetectingMotion(object_type=self.object_designator.type)
                .resolve()
                .perform()
            )