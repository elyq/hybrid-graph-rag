# Node: DetectAction.perform
# ID: DetectAction.Action.perform_d78b36ce
# Score: 1.0
# Source: sibling

        @with_tree
        def perform(self) -> Any:
            return (
                DetectingMotion(object_type=self.object_designator.type)
                .resolve()
                .perform()
            )