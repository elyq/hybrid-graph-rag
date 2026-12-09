# Node: DetectAction.Action.perform
# ID: DetectAction.Action.perform_d78b36ce
# Score: 0.8885902166366577
# Source: framework

        @with_tree
        def perform(self) -> Any:
            return (
                DetectingMotion(object_type=self.object_designator.type)
                .resolve()
                .perform()
            )