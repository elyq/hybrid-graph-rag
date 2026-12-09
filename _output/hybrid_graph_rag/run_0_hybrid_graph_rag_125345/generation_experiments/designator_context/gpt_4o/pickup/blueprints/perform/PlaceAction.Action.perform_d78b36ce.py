# Node: PlaceAction.Action.perform
# ID: PlaceAction.Action.perform_d78b36ce
# Score: 0.8991178274154663
# Source: framework

        @with_tree
        def perform(self) -> None:
            PlaceMotion(
                object_desig=self.object_designator,
                arm=self.arm,
                target=self.target_location,
            ).resolve().perform()